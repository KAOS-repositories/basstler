"""
The call tree of a flow example's run through the project's own code, folded where calls
repeat.
"""

from __future__ import annotations

import functools
import inspect
import json
import operator
import os
import pkgutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import CodeType, FrameType

from cyclopts import App

from basstler.environment import EnvironmentFlag, InterpreterVariable
from basstler.flows.construct import Flow, FlowExample
from basstler.flows.exceptions import (
    FlowRunNotTraced,
    FlowTraceFailed,
    NoMonitoringToolFree,
)
from basstler.json_model import ValidatedJSONModel
from basstler.python_module import PythonModule
from basstler.python_source_file import INITIALIZER_STEM, PythonSourceFile
from basstler.text_file import UTF_8

MONITORING_TOOL_COUNT = 6
"""
How many tools :mod:`sys.monitoring` offers, numbered from zero.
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

# %% the traced tree


class TracedCall(ValidatedJSONModel):
    """
    One call into the project's own code, and the calls it made in turn.
    """

    function: str
    """
    The function's dotted name, such as ``toy_shop.ordering.Pricing.price_of``.
    """

    path: Path
    """
    The file defining the function.
    """

    qualified_name: str
    """
    The function's name within its module, such as ``Pricing.price_of``.
    """

    caller_path: Path | None = None
    """
    The file of the code that made the call, ``None`` for the root and where that code
    is not the project's.
    """

    call_line: int | None = None
    """
    The line of that file the call was made on, ``None`` wherever the file is.
    """

    returned_truth: bool | None = None
    """
    What the call returned when it returned a truth value, else ``None``.
    """

    count: int = 1
    """
    How many times in a row the call was made with this same tree below it.
    """

    calls: tuple[TracedCall, ...] = ()
    """
    The calls it made, in order.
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

    def repeats(self, other: TracedCall) -> bool:
        """
        :return: Whether this call is *other* made again: the same in everything but
            how many times it was made.
        """
        return replace(self, count=other.count) == other

    def folded(self) -> TracedCall:
        """
        :return: This call with consecutive calls of the same shape below it merged
            into one, counting how many it stands for.
        """
        merged: list[TracedCall] = []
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

    run: TracedCall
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

    code: CodeType
    """
    The code the call runs.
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
class CallRecorder:
    """
    Records the calls into code under the source roots while monitoring is on.
    """

    source_roots: tuple[Path, ...]
    """
    The directories holding the project's own code.
    """

    root: CallRecord = field(
        default_factory=lambda: CallRecord(
            code=CallRecorder.__init__.__code__, caller_path=None, call_line=None
        )
    )
    """
    What every recorded call is made below.
    """

    open_calls: list[CallRecord | None] = field(default_factory=list)
    """
    The recorded calls still running, innermost last; ``None`` for code recorded as part
    of its caller.
    """

    is_project_file: dict[str, bool] = field(default_factory=dict)
    """
    Whether each file seen lies under a source root.
    """

    suspended: dict[FrameType, CallRecord | None] = field(default_factory=dict)
    """
    The calls of generators that yielded, by their frame, continued when they resume.
    """

    ran_lines: dict[str, set[int]] = field(default_factory=dict)
    """
    The lines of the project's code that ran, by the name of the file holding them.
    """

    def is_project_code(self, code: CodeType) -> bool:
        """
        :return: Whether *code* was read from a file under a source root.
        """
        known = self.is_project_file.get(code.co_filename)
        if known is not None:
            return known
        path = Path(code.co_filename).resolve()
        found = not code.co_filename.startswith(COMPILED_FROM_TEXT_OPENING) and any(
            path.is_relative_to(root) for root in self.source_roots
        )
        self.is_project_file[code.co_filename] = found
        return found

    def started(self, code: CodeType, offset: int) -> object:
        """
        Open a call of *code* when it starts.
        """
        if not self.is_project_code(code):
            return sys.monitoring.DISABLE
        self.open_call(code, caller=sys._getframe(1).f_back)
        return None

    def resumed(self, code: CodeType, offset: int) -> object:
        """
        Continue the call of a generator of *code* when it resumes.
        """
        if not self.is_project_code(code):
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
        if self.is_project_code(code):
            self.reopen_call(code, sys._getframe(1))

    def reopen_call(self, code: CodeType, frame: FrameType) -> None:
        """
        Continue the call *frame* runs when it yielded before, else open a call of
        *code*: a generator started before recording began.
        """
        if frame in self.suspended:
            self.open_calls.append(self.suspended.pop(frame))
            return
        self.open_call(code, caller=frame.f_back)

    def open_call(self, code: CodeType, caller: FrameType | None) -> None:
        """
        Open a call of *code* made from *caller*, below the innermost open recorded
        call; where the call was made is kept only for a caller in the project's code.
        """
        if self.is_part_of_caller(code):
            self.open_calls.append(None)
            return
        if caller is None or not self.is_project_code(caller.f_code):
            record = CallRecord(code=code, caller_path=None, call_line=None)
        else:
            record = CallRecord(
                code=code,
                caller_path=Path(caller.f_code.co_filename),
                call_line=caller.f_lineno,
            )
        self.innermost().calls.append(record)
        self.open_calls.append(record)

    def ended(self, code: CodeType, offset: int, value: object) -> object:
        """
        Close the innermost open call of *code* when it returns.
        """
        if not self.is_project_code(code):
            return sys.monitoring.DISABLE
        self.close_call(code, value)
        return None

    def yielded(self, code: CodeType, offset: int, value: object) -> object:
        """
        Suspend the call of a generator of *code* when it yields, to continue it when
        the generator resumes.
        """
        if not self.is_project_code(code):
            return sys.monitoring.DISABLE
        self.suspended[sys._getframe(1)] = self.close_call(code, None)
        return None

    def unwound(self, code: CodeType, offset: int, exception: BaseException) -> None:
        """
        Close the innermost open call of *code* when an exception leaves it.

        .. note:: The event cannot be disabled, so code outside the source roots is
            skipped on every exception leaving it.
        """
        if self.is_project_code(code):
            self.close_call(code, None)

    def close_call(self, code: CodeType, value: object) -> CallRecord | None:
        """
        Close the innermost open call of *code*, keeping what it returned when that is a
        truth value.

        :return: The call closed, or ``None`` for code recorded as part of its caller.
        """
        while self.open_calls:
            record = self.open_calls.pop()
            if record is None and self.is_part_of_caller(code):
                return None
            if record is not None and record.code is code:
                if isinstance(value, bool):
                    record.returned_truth = value
                return record
        return None

    def line_ran(self, code: CodeType, line_number: int) -> object:
        """
        Note that *line_number* of *code* ran; each line is noted once.
        """
        if self.is_project_code(code):
            self.ran_lines.setdefault(code.co_filename, set()).add(line_number)
        return sys.monitoring.DISABLE

    @staticmethod
    def is_part_of_caller(code: CodeType) -> bool:
        """
        :return: Whether *code* is no function with a dotted path of its own - a class
            or module body, a lambda, a comprehension, a local function - so its calls
            are recorded below the call it runs in.
        """
        return (
            UNADDRESSABLE_SCOPE_OPENING in code.co_qualname
            or not code.co_flags & inspect.CO_OPTIMIZED
        )

    def innermost(self) -> CallRecord:
        """
        :return: The innermost open recorded call, or the root when none is open.
        """
        return next(
            (record for record in reversed(self.open_calls) if record is not None),
            self.root,
        )

    @contextmanager
    def monitoring(self) -> Iterator[None]:
        """
        Record calls and the lines that run while the block runs; the monitoring tool is
        given back however the block ends.

        :raises NoMonitoringToolFree: If every monitoring tool is taken.
        """
        names = {
            tool: sys.monitoring.get_tool(tool) for tool in range(MONITORING_TOOL_COUNT)
        }
        tool = next((tool for tool, name in names.items() if name is None), None)
        if tool is None:
            raise NoMonitoringToolFree(
                tools={tool: str(name) for tool, name in names.items()}
            )
        events = sys.monitoring.events
        callbacks = {
            events.PY_START: self.started,
            events.PY_RESUME: self.resumed,
            events.PY_THROW: self.thrown_into,
            events.PY_RETURN: self.ended,
            events.PY_YIELD: self.yielded,
            events.PY_UNWIND: self.unwound,
            events.LINE: self.line_ran,
        }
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
        :raises FlowRunNotTraced: If the example never ran its flow's run.
        """
        flow = example.build_flow()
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
                self.build_traced_call(run), caller_path=None, call_line=None
            ).folded(),
            ran_lines={
                Path(name): tuple(sorted(lines))
                for name, lines in sorted(recorder.ran_lines.items())
            },
        )

    def build_traced_call(self, record: CallRecord) -> TracedCall:
        """
        :return: *record* and the calls below it, as their traced tree.
        """
        return TracedCall(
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
        completed = subprocess.run(
            [sys.executable, "-m", __name__, self.example]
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
        return FlowTrace.from_json(json.loads(completed.stdout.splitlines()[-1]))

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

tracing_app = App(help="Trace one flow example and print its call tree as JSON.")
"""
The tracing process's command line.
"""


@tracing_app.default
def trace_example(example: str, *source_roots: Path) -> None:
    """
    Trace *example*, given as ``<module>:<class>``, through the code under
    *source_roots*, and print the trace as one line of JSON.
    """
    trace = FlowTracing.run_in_this_process(example, tuple(source_roots))
    sys.stdout.write("\n" + json.dumps(trace.to_json()) + "\n")


if __name__ == "__main__":
    tracing_app()
