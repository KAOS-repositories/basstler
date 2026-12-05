"""
The call tree of a flow example's run through the project's own code, folded where calls
repeat.
"""

from __future__ import annotations

import ast
import functools
import inspect
import json
import operator
import os
import pkgutil
import subprocess
import sys
import sysconfig
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from tempfile import TemporaryDirectory
from dataclasses import dataclass, field, replace
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from types import CodeType, FrameType, FunctionType
from typing import Annotated, Literal, Self
from unittest.mock import NonCallableMock

from cyclopts import App
from pydantic import Field

from basstler.class_property import classproperty
from basstler.environment import EnvironmentFlag, InterpreterVariable
from basstler.flows.construct import Flow, FlowExample
from basstler.flows.exceptions import (
    FlowRunNotTraced,
    FlowSourceIncomplete,
    FlowTraceFailed,
    NoMonitoringToolFree,
)
from basstler.json_model import ValidatedJSONModel
from basstler.flows.flow_parts import FlowPart
from basstler.flows.locations import FlowsLocation
from basstler.flows.source_definitions import LOCALS_PART
from basstler.python_module import SEPARATOR, PythonModule
from basstler.python_source_file import INITIALIZER_STEM, PythonSourceFile
from basstler.text_file import UTF_8, TextFile

MONITORING_TOOL_COUNT = 6
"""
How many tools :mod:`sys.monitoring` offers, numbered from zero.
"""

RESERVED_MONITORING_TOOLS = (
    sys.monitoring.DEBUGGER_ID,
    sys.monitoring.COVERAGE_ID,
    sys.monitoring.PROFILER_ID,
    sys.monitoring.OPTIMIZER_ID,
)
"""
The tools :mod:`sys.monitoring` sets aside for debuggers, coverage tools, profilers and
optimizers.
"""

TOOL_NAME = "basstler-flows"
"""
The name the tracer registers with :mod:`sys.monitoring`.
"""

COMPILED_FROM_TEXT_OPENING = "<"
"""
What opens the file name of code compiled from text rather than read from a file, such
as ``<string>``.
"""

UNADDRESSABLE_SCOPE_OPENING = "<"
"""
What opens a part of a qualified name no dotted path reaches: a module's body, a lambda,
a generator expression, or the scope of a function local to another (``<locals>``).
"""

PINNED_HASH_SEED = "0"
"""
The hash seed every trace runs with.
"""

CODE_UNIT_SIZE = 2
"""
How many bytes of a code object's bytecode one entry of its positions covers.
"""


class InstalledCodePath(StrEnum):
    """
    The kinds of directory :mod:`sysconfig` names that hold code installed into the
    interpreter rather than written in the project.
    """

    STANDARD_LIBRARY = "stdlib"
    """
    The standard library written in Python.
    """

    PLATFORM_STANDARD_LIBRARY = "platstdlib"
    """
    The standard library's platform-specific part.
    """

    PURE_LIBRARIES = "purelib"
    """
    Installed distributions written in Python.
    """

    PLATFORM_LIBRARIES = "platlib"
    """
    Installed distributions with platform-specific parts.
    """


class CodeOwner(StrEnum):
    """
    Whose code a function is, as the tracer tells it apart.
    """

    PROJECT = "project"
    """
    The project's own code, under a source root.
    """

    STAND_IN = "stand-in"
    """
    Code under the project root but outside its source roots and installed libraries,
    such as a test's fake: recorded as one call, never inside.
    """

    OTHER = "other"
    """
    Any other code, such as a library: never recorded.
    """


# %% the traced tree


class TracedCall(ValidatedJSONModel):
    """
    One call a flow example's run made, and the calls it made in turn.

    Each shape a call is recorded in is a subclass carrying a tag of its own.
    """

    function: str
    """
    The dotted name the call is shown by, such as
    ``toy_shop.ordering.Pricing.price_of``.
    """

    caller_path: Path | None = field(default=None, kw_only=True)
    """
    The file of the code that made the call, ``None`` for the root and where that code
    is not the project's.
    """

    call_line: int | None = field(default=None, kw_only=True)
    """
    The line of that file the call was made on, ``None`` wherever the file is.
    """

    count: int = field(default=1, kw_only=True)
    """
    How many times in a row the call was made with this same tree below it.
    """

    calls: tuple[AnyTracedCall, ...] = field(default=(), kw_only=True)
    """
    The calls it made, in order; none below a call outside the project.
    """

    @classproperty
    def outside_the_project(cls) -> bool:
        """
        Whether the call ran code outside the project's source roots, such as a test's
        fake or a mock, so nothing below it is kept.
        """
        return True

    def repeats(self, other: TracedCall) -> bool:
        """
        :return: Whether this call is *other* made again: the same in everything but
            how many times it was made.
        """
        return replace(self, count=other.count) == other

    def folded(self) -> Self:
        """
        :return: This call with consecutive calls of the same shape below it merged
            into one, counting how many it stands for.
        """
        merged: list[AnyTracedCall] = []
        for call in (call.folded() for call in self.calls):
            if merged and call.repeats(merged[-1]):
                merged[-1] = replace(merged[-1], count=merged[-1].count + call.count)
                continue
            merged.append(call)
        return replace(self, calls=tuple(merged))

    def calls_counted(self) -> int:
        """
        :return: How many calls this tree stands for, itself included.
        """
        return self.count * (1 + sum(call.calls_counted() for call in self.calls))


class DefinedCall(TracedCall):
    """
    A call shown as a function the project defines.
    """

    path: Path = field(kw_only=True)
    """
    The file defining the function.
    """

    qualified_name: str = field(kw_only=True)
    """
    The function's name within its module, such as ``Pricing.price_of``.
    """

    @property
    def module(self) -> PythonModule:
        """
        The module defining the function, named below its source root.
        """
        return PythonModule.from_dotted_name(
            self.function.removesuffix(f".{self.qualified_name}")
        )

    @property
    def source_root(self) -> Path:
        """
        The directory the module's name is relative to.
        """
        is_package = self.path.stem == INITIALIZER_STEM
        return self.path.parents[len(self.module.parts) - (0 if is_package else 1)]


class ProjectCall(DefinedCall):
    """
    A call into the project's own code.
    """

    kind: Literal["ProjectCall"] = field(default="ProjectCall", kw_only=True)
    """
    The tag a call of this shape carries.
    """

    returned_truth: bool | None = field(default=None, kw_only=True)
    """
    What the call returned when it returned a truth value, else ``None``.
    """

    @classproperty
    def outside_the_project(cls) -> bool:
        """
        :attr:`TracedCall.outside_the_project`: never, so what runs below it is kept.
        """
        return False


class StandInCall(DefinedCall):
    """
    A call into a stand-in, such as a test's fake subclass, shown as the project's
    method it overrides.
    """

    kind: Literal["StandInCall"] = field(default="StandInCall", kw_only=True)
    """
    The tag a call of this shape carries.
    """


class CallNamedByItsLine(TracedCall):
    """
    A call outside the project that no project function stands for, such as a mock's
    or a duck-typed fake's, shown as its calling line names it, such as
    ``self.ledger.record``.
    """

    kind: Literal["CallNamedByItsLine"] = field(
        default="CallNamedByItsLine", kw_only=True
    )
    """
    The tag a call of this shape carries.
    """


AnyTracedCall = Annotated[
    ProjectCall | StandInCall | CallNamedByItsLine, Field(discriminator="kind")
]
"""
One traced call, read as the shape its tag names.
"""


class FlowTrace(ValidatedJSONModel):
    """
    The traced run of one flow example, and what its flow class declares about itself.
    """

    flow_class: str
    """
    The flow class's qualified name.
    """

    trigger: str | None
    """
    How the flow is started, as its :attr:`Flow.trigger` says.
    """

    tags: tuple[str, ...]
    """
    Its :attr:`Flow.tags`.
    """

    run: ProjectCall
    """
    The call of the flow's run and everything below it.
    """

    ran_lines: dict[Path, tuple[int, ...]] = field(default_factory=dict)
    """
    The lines of each project file that ran during the example, in any call.
    """


# %% recording


@dataclass
class CallRecord:
    """
    A call being recorded, which more calls are added to while it runs.
    """

    code: CodeType | None
    """
    The code the call runs; ``None`` for a mock, which runs none of the project's or
    its tests', and for the root every recorded call is made below.
    """

    caller_path: Path | None
    """
    The file of the code that made the call, ``None`` when that code is not the
    project's.
    """

    call_line: int | None
    """
    The line the call was made on, ``None`` when the code making it is not the
    project's.
    """

    returned_truth: bool | None = None
    """
    What the call returned when it returned a truth value.
    """

    stands_in_for: CodeType | str | None = None
    """
    For a call into a stand-in, the project function it overrides, else the name the
    calling line uses; ``None`` for a call into the project's code.
    """

    calls: list[CallRecord] = field(default_factory=list)
    """
    The calls it made so far.
    """

    def first_call_of(self, code: CodeType) -> CallRecord | None:
        """
        :return: The first call below this one, depth first, running *code*.
        """
        for call in self.calls:
            if call.code is code:
                return call
            found = call.first_call_of(code)
            if found is not None:
                return found
        return None


@dataclass
class LineRecorder:
    """
    Records the lines of the code under the source roots that run while monitoring is
    on.
    """

    source_roots: tuple[Path, ...]
    """
    The directories holding the project's own code.
    """

    code_owners: dict[str, CodeOwner] = field(default_factory=dict)
    """
    Whose code each file seen holds.
    """

    ran_lines: dict[str, set[int]] = field(default_factory=dict)
    """
    The lines of the project's code that ran, by the name of the file holding them.
    """

    @cached_property
    def project_root(self) -> Path:
        """
        The directory holding every source root.
        """
        return Path(os.path.commonpath([root.parent for root in self.source_roots]))

    @cached_property
    def installed_code_directories(self) -> tuple[Path, ...]:
        """
        The directories of the interpreter's standard library and installed libraries.
        """
        paths = sysconfig.get_paths()
        return tuple(Path(paths[kind]).resolve() for kind in InstalledCodePath)

    def owner_of(self, code: CodeType) -> CodeOwner:
        """
        :return: Whose code *code* is, by the file it was read from; an installed library
            is no code of the project wherever it lies.
        """
        known = self.code_owners.get(code.co_filename)
        if known is not None:
            return known
        path = Path(code.co_filename).resolve()
        if code.co_filename.startswith(COMPILED_FROM_TEXT_OPENING) or any(
            path.is_relative_to(directory)
            for directory in self.installed_code_directories
        ):
            owner = CodeOwner.OTHER
        elif any(path.is_relative_to(root) for root in self.source_roots):
            owner = CodeOwner.PROJECT
        elif path.is_relative_to(self.project_root):
            owner = CodeOwner.STAND_IN
        else:
            owner = CodeOwner.OTHER
        self.code_owners[code.co_filename] = owner
        return owner

    def is_project_code(self, code: CodeType) -> bool:
        """
        :return: Whether *code* was read from a file under a source root.
        """
        return self.owner_of(code) is CodeOwner.PROJECT

    def line_ran(self, code: CodeType, line_number: int) -> object:
        """
        Note that *line_number* of *code* ran; each line is noted once.
        """
        if self.is_project_code(code):
            self.ran_lines.setdefault(code.co_filename, set()).add(line_number)
        return sys.monitoring.DISABLE

    def callbacks(self) -> dict[int, Callable[..., object]]:
        """
        :return: The function each :mod:`sys.monitoring` event recorded is handed to.
        """
        return {sys.monitoring.events.LINE: self.line_ran}

    @contextmanager
    def monitoring(self) -> Iterator[None]:
        """
        Record what runs while the block runs, with a tool none of
        :data:`RESERVED_MONITORING_TOOLS` names while one is free; the tool is given back
        however the block ends.

        :raises NoMonitoringToolFree: If every monitoring tool is taken.
        """
        names = {
            tool: sys.monitoring.get_tool(tool) for tool in range(MONITORING_TOOL_COUNT)
        }
        tool = min(
            (tool for tool, name in names.items() if name is None),
            key=lambda free: (free in RESERVED_MONITORING_TOOLS, free),
            default=None,
        )
        if tool is None:
            raise NoMonitoringToolFree(
                tools={tool: str(name) for tool, name in names.items()}
            )
        events = sys.monitoring.events
        callbacks = self.callbacks()
        sys.monitoring.use_tool_id(tool, TOOL_NAME)
        with ExitStack() as release:
            release.callback(sys.monitoring.free_tool_id, tool)
            for event, callback in callbacks.items():
                sys.monitoring.register_callback(tool, event, callback)
                release.callback(sys.monitoring.register_callback, tool, event, None)
            release.callback(sys.monitoring.set_events, tool, events.NO_EVENTS)
            sys.monitoring.restart_events()
            sys.monitoring.set_events(tool, functools.reduce(operator.or_, callbacks))
            yield


@dataclass
class CallRecorder(LineRecorder):
    """
    Records the calls into code under the source roots, and the lines that run, while
    monitoring is on.
    """

    root: CallRecord = field(
        default_factory=lambda: CallRecord(code=None, caller_path=None, call_line=None)
    )
    """
    What every recorded call is made below.
    """

    open_calls: list[CallRecord | CodeType] = field(default_factory=list)
    """
    The recorded calls still running, innermost last; the code itself for code
    recorded as part of its caller or run from outside the project's code.
    """

    call_names: dict[str, dict[tuple[int | None, ...], str]] = field(
        default_factory=dict
    )
    """
    The name each call of a file is written with, by the call's source position.
    """

    suspended: dict[FrameType, CallRecord | CodeType] = field(default_factory=dict)
    """
    The calls of generators that yielded, by their frame, continued when they resume.
    """

    def callbacks(self) -> dict[int, Callable[..., object]]:
        """
        :meth:`LineRecorder.callbacks`, with the events that start, end and make calls.
        """
        events = sys.monitoring.events
        return super().callbacks() | {
            events.PY_START: self.started,
            events.PY_RESUME: self.resumed,
            events.PY_THROW: self.thrown_into,
            events.PY_RETURN: self.ended,
            events.PY_YIELD: self.yielded,
            events.PY_UNWIND: self.unwound,
            events.CALL: self.called,
        }

    def started(self, code: CodeType, offset: int) -> object:
        """
        Open a call of *code* when it starts.
        """
        if self.owner_of(code) is CodeOwner.OTHER:
            return sys.monitoring.DISABLE
        self.open_call(code, sys._getframe(1))
        return None

    def resumed(self, code: CodeType, offset: int) -> object:
        """
        Continue the call of a generator of *code* when it resumes.
        """
        if self.owner_of(code) is CodeOwner.OTHER:
            return sys.monitoring.DISABLE
        self.reopen_call(code, sys._getframe(1))
        return None

    def thrown_into(
        self, code: CodeType, offset: int, exception: BaseException
    ) -> None:
        """
        Continue the call of a generator of *code* when an exception is thrown into it.

        .. note:: The event cannot be disabled, so code outside the source roots is
            skipped on every throw.
        """
        if self.owner_of(code) is not CodeOwner.OTHER:
            self.reopen_call(code, sys._getframe(1))

    def reopen_call(self, code: CodeType, frame: FrameType) -> None:
        """
        Continue the call *frame* runs when it yielded before, else open a call of
        *code*: a generator started before recording began.
        """
        if frame in self.suspended:
            self.open_calls.append(self.suspended.pop(frame))
            return
        self.open_call(code, frame)

    def open_call(self, code: CodeType, frame: FrameType) -> None:
        """
        Open the call of *code* *frame* runs, below the innermost open recorded call;
        where the call was made is kept only for a caller in the project's code.

        A stand-in is recorded only where the project's code calls it.
        """
        caller = frame.f_back
        called_from_project = caller is not None and self.is_project_code(caller.f_code)
        is_stand_in = self.owner_of(code) is CodeOwner.STAND_IN
        if (is_stand_in and not called_from_project) or (
            not is_stand_in and self.is_part_of_caller(code)
        ):
            self.open_calls.append(code)
            return
        if not called_from_project:
            record = CallRecord(code=code, caller_path=None, call_line=None)
        else:
            record = CallRecord(
                code=code,
                caller_path=Path(caller.f_code.co_filename),
                call_line=caller.f_lineno,
                stands_in_for=(
                    self.overridden_code(code, frame)
                    or self.call_name(caller.f_code, caller.f_lasti)
                    or code.co_qualname
                )
                if is_stand_in
                else None,
            )
        self.innermost().calls.append(record)
        self.open_calls.append(record)

    def overridden_code(self, code: CodeType, frame: FrameType) -> CodeType | None:
        """
        :return: The code of the project's method that the method *code* overrides, as
            the class of the call's first argument inherits it, or ``None``.
        """
        if code.co_argcount == 0:
            return None
        receiver = frame.f_locals.get(code.co_varnames[0])
        owner_class = receiver if isinstance(receiver, type) else type(receiver)
        for ancestor in owner_class.__mro__:
            defined = vars(ancestor).get(code.co_name)
            if isinstance(defined, staticmethod | classmethod):
                defined = defined.__func__
            if isinstance(defined, FunctionType) and self.is_project_code(
                defined.__code__
            ):
                return defined.__code__
        return None

    def call_name(self, code: CodeType, offset: int) -> str | None:
        """
        :return: The name the call at *offset* of *code* is written with, such as
            ``self.ledger.record``, or ``None`` where no call is written there.
        """
        if code.co_filename not in self.call_names:
            tree = ast.parse(PythonSourceFile(Path(code.co_filename)).read())
            self.call_names[code.co_filename] = {
                (node.lineno, node.end_lineno, node.col_offset, node.end_col_offset): (
                    ast.unparse(node.func)
                )
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
            }
        position = tuple(list(code.co_positions())[offset // CODE_UNIT_SIZE])
        return self.call_names[code.co_filename].get(position)

    def called(
        self, code: CodeType, offset: int, called: object, first_argument: object
    ) -> object:
        """
        Record a call the project's code makes of a mock, which runs none of the
        project's code.
        """
        if not self.is_project_code(code):
            return sys.monitoring.DISABLE
        if not isinstance(called, NonCallableMock):
            return None
        position = list(code.co_positions())[offset // CODE_UNIT_SIZE]
        self.innermost().calls.append(
            CallRecord(
                code=None,
                caller_path=Path(code.co_filename),
                call_line=position[0],
                stands_in_for=self.call_name(code, offset) or type(called).__name__,
            )
        )
        return None

    def ended(self, code: CodeType, offset: int, value: object) -> object:
        """
        Close the innermost open call of *code* when it returns.
        """
        if self.owner_of(code) is CodeOwner.OTHER:
            return sys.monitoring.DISABLE
        self.close_call(code, value)
        return None

    def yielded(self, code: CodeType, offset: int, value: object) -> object:
        """
        Suspend the call of a generator of *code* when it yields, to continue it when
        the generator resumes.
        """
        if self.owner_of(code) is CodeOwner.OTHER:
            return sys.monitoring.DISABLE
        closed = self.close_call(code, None)
        if closed is not None:
            self.suspended[sys._getframe(1)] = closed
        return None

    def unwound(self, code: CodeType, offset: int, exception: BaseException) -> None:
        """
        Close the innermost open call of *code* when an exception leaves it.

        .. note:: The event cannot be disabled, so code outside the source roots is
            skipped on every exception leaving it.
        """
        if self.owner_of(code) is not CodeOwner.OTHER:
            self.close_call(code, None)

    def close_call(self, code: CodeType, value: object) -> CallRecord | CodeType | None:
        """
        Close the innermost open call of *code*, keeping what it returned when that is a
        truth value.

        :return: What was open for it: its recorded call, or *code* itself where it was
            not recorded; ``None`` when nothing was.
        """
        while self.open_calls:
            opened = self.open_calls.pop()
            if opened is code:
                return opened
            if isinstance(opened, CallRecord) and opened.code is code:
                if isinstance(value, bool):
                    opened.returned_truth = value
                return opened
        return None

    @staticmethod
    def is_part_of_caller(code: CodeType) -> bool:
        """
        :return: Whether *code* is no function with a dotted path of its own - a class
            or module body, a lambda, a comprehension, a local function - so its calls
            are recorded below the call it runs in; a method of a local class has one.
        """
        scope, _, name = code.co_qualname.rpartition(f"{LOCALS_PART}{SEPARATOR}")
        return (
            UNADDRESSABLE_SCOPE_OPENING in name
            or (bool(scope) and SEPARATOR not in name)
            or not code.co_flags & inspect.CO_OPTIMIZED
        )

    def innermost(self) -> CallRecord:
        """
        :return: The innermost open recorded call, or the root when none is open.
        """
        return next(
            (
                opened
                for opened in reversed(self.open_calls)
                if isinstance(opened, CallRecord)
            ),
            self.root,
        )


# %% tracing an example


@dataclass(frozen=True)
class CallTracer:
    """
    Traces a flow example's run through the code under the source roots.
    """

    source_roots: tuple[Path, ...]
    """
    The directories holding the project's own code.
    """

    def trace(self, example: FlowExample[Flow], example_name: str) -> FlowTrace:
        """
        :param example: The example to run.
        :param example_name: The example as ``<module>:<class>``, for an error.
        :return: The call tree of its flow's run, repeated calls folded.
        :raises FlowSourceIncomplete: If the flow takes its run from a flow it extends.
        :raises FlowRunNotTraced: If the example never ran its flow's run.
        """
        flow = example.build_flow()
        flow_class = type(flow)
        if (
            flow_class.run.__qualname__
            != f"{flow_class.__qualname__}.{Flow.run.__name__}"
        ):
            raise FlowSourceIncomplete(
                class_name=flow_class.__qualname__,
                path=Path(inspect.getfile(flow_class)),
                missing=(FlowPart.OWN_RUN,),
            )
        run_code = type(flow).run.__code__
        recorder = CallRecorder(
            source_roots=tuple(root.resolve() for root in self.source_roots)
        )
        with recorder.monitoring():
            example.run(flow)
        run = recorder.root.first_call_of(run_code)
        if run is None:
            raise FlowRunNotTraced(
                example=example_name, run_function=run_code.co_qualname
            )
        return FlowTrace(
            flow_class=type(flow).__qualname__,
            trigger=type(flow).trigger,
            tags=type(flow).tags,
            run=replace(
                self.build_project_call(run), caller_path=None, call_line=None
            ).folded(),
            ran_lines={
                Path(name): tuple(sorted(lines))
                for name, lines in sorted(recorder.ran_lines.items())
            },
        )

    def build_traced_call(self, record: CallRecord) -> AnyTracedCall:
        """
        :return: *record* and the calls below it, as their traced tree; a call outside
            the project as one call, named as the project knows it.
        """
        if isinstance(record.stands_in_for, CodeType):
            return StandInCall(
                function=self.qualify(record.stands_in_for),
                path=Path(record.stands_in_for.co_filename),
                qualified_name=record.stands_in_for.co_qualname,
                caller_path=record.caller_path,
                call_line=record.call_line,
            )
        if isinstance(record.stands_in_for, str):
            return CallNamedByItsLine(
                function=record.stands_in_for,
                caller_path=record.caller_path,
                call_line=record.call_line,
            )
        return self.build_project_call(record)

    def build_project_call(self, record: CallRecord) -> ProjectCall:
        """
        :return: *record*, a call into the project's code, and the calls below it.
        """
        return ProjectCall(
            function=self.qualify(record.code),
            path=Path(record.code.co_filename),
            qualified_name=record.code.co_qualname,
            caller_path=record.caller_path,
            call_line=record.call_line,
            returned_truth=record.returned_truth,
            calls=tuple(self.build_traced_call(call) for call in record.calls),
        )

    def qualify(self, code: CodeType) -> str:
        """
        :return: The dotted name of the function *code* runs, its module named below
            the source root holding it.
        """
        path = Path(code.co_filename)
        root = next(
            root
            for root in self.source_roots
            if path.resolve().is_relative_to(root.resolve())
        )
        module = PythonSourceFile(path).module_below(root, PythonModule(()))
        return f"{module.absolute.dotted_name}.{code.co_qualname}"


@dataclass(frozen=True)
class FlowTracing:
    """
    Traces one flow example in a process of its own.
    """

    example: str
    """
    The example, as ``<module>:<class>``.
    """

    source_roots: tuple[Path, ...]
    """
    The directories holding the project's own code.
    """

    def trace(self) -> FlowTrace:
        """
        :return: The example's traced run.
        :raises FlowTraceFailed: If the tracing process fails.
        """
        import_path = InterpreterVariable.IMPORT_PATH.read()
        environment = dict(os.environ)
        environment[InterpreterVariable.HASH_SEED] = PINNED_HASH_SEED
        environment[InterpreterVariable.UTF8_MODE] = EnvironmentFlag.ON
        environment[InterpreterVariable.IMPORT_PATH] = os.pathsep.join(
            [str(root) for root in self.source_roots]
            + ([import_path] if import_path else [])
        )
        with TemporaryDirectory() as directory:
            output = Path(directory) / FlowsLocation.TRACE
            completed = subprocess.run(
                [sys.executable, "-m", __name__, self.example, str(output)]
                + [str(root) for root in self.source_roots],
                capture_output=True,
                encoding=UTF_8,
                env=environment,
                check=False,
            )
            if completed.returncode != 0:
                raise FlowTraceFailed(
                    status=completed.returncode,
                    detail=completed.stderr,
                    example=self.example,
                )
            return FlowTrace.from_json(json.loads(TextFile(output).read()))

    @classmethod
    def run_in_this_process(
        cls, example: str, source_roots: tuple[Path, ...]
    ) -> FlowTrace:
        """
        Trace *example* here, in the process the tracing runs in.
        """
        example_class: type[FlowExample[Flow]] = pkgutil.resolve_name(example)
        return CallTracer(source_roots=source_roots).trace(example_class(), example)


# %% the tracing process

tracing_app = App(help="Trace one flow example and write its call tree as JSON.")
"""
The tracing process's command line.
"""


@tracing_app.default
def trace_example(example: str, output: Path, *source_roots: Path) -> None:
    """
    Trace *example*, given as ``<module>:<class>``, through the code under
    *source_roots*, and write the trace to *output* as JSON.
    """
    trace = FlowTracing.run_in_this_process(example, tuple(source_roots))
    TextFile(output).write(json.dumps(trace.to_json()))


if __name__ == "__main__":
    tracing_app()
