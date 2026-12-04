"""
The call tree of a flow example's run through the project's own code, recorded with
:mod:`sys.monitoring` and folded where calls repeat.
"""

from __future__ import annotations

import json
import os
import pkgutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from types import CodeType, FrameType
from typing import Any

from cyclopts import App

from basstler.flows.construct import Flow, FlowExample
from basstler.flows.exceptions import FlowRunNotTraced, FlowTraceFailed
from basstler.json_model import ValidatedJSONModel
from basstler.text_file import UTF_8

MONITORING = sys.monitoring
"""
CPython's monitoring of execution events (:pep:`669`).
"""

TOOL_NAME = "basstler-flows"
"""
The name the tracer registers with :mod:`sys.monitoring`.
"""

UNADDRESSABLE_SCOPE_OPENING = "<"
"""
What opens a part of a qualified name no dotted path reaches: a module's body, a lambda,
a generator expression, or the scope of a function local to another (``<locals>``).
"""

INITIALISER = "__init__"
"""
The stem of a package's own module.
"""

PINNED_HASH_SEED = "0"
"""
The hash seed every trace runs with, so sets and hashes iterate in one order.
"""


class TracingVariable(StrEnum):
    """
    The environment variables a tracing process is started with.
    """

    HASH_SEED = "PYTHONHASHSEED"
    """
    Pins the order sets of strings iterate in.
    """

    PATH = "PYTHONPATH"
    """
    Puts the project's source roots on the import path.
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
    def shape(self) -> tuple[Any, ...]:
        """
        What makes two calls in a row the same call repeated: everything but the count.
        """
        return (
            self.function,
            self.call_line,
            self.returned_truth,
            tuple((call.shape, call.count) for call in self.calls),
        )

    def folded(self) -> TracedCall:
        """
        :return: This call with consecutive calls of the same shape below it merged
            into one, counting how many it stands for.
        """
        merged: list[TracedCall] = []
        for call in (call.folded() for call in self.calls):
            if merged and merged[-1].shape == call.shape:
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
    The traced run of one flow example.
    """

    flow_path: Path
    """
    The file defining the flow class.
    """

    flow_class: str
    """
    The flow class's qualified name.
    """

    run: TracedCall
    """
    The call of the flow's run and everything below it.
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

    def is_project_code(self, code: CodeType) -> bool:
        """
        :return: Whether *code* lies in a file under a source root.
        """
        known = self.is_project_file.get(code.co_filename)
        if known is not None:
            return known
        path = Path(code.co_filename).resolve()
        found = any(path.is_relative_to(root) for root in self.source_roots)
        self.is_project_file[code.co_filename] = found
        return found

    def started(self, code: CodeType, offset: int) -> object:
        """
        Open a call of *code* when it starts or a generator of it resumes.
        """
        if not self.is_project_code(code):
            return MONITORING.DISABLE
        self.open_call(code, caller=sys._getframe(1).f_back)
        return None

    def thrown_into(
        self, code: CodeType, offset: int, exception: BaseException
    ) -> None:
        """
        Open a call of *code* again when an exception is thrown into a generator of it.

        .. note:: The event cannot be disabled, so code outside the source roots is
            skipped on every throw.
        """
        if self.is_project_code(code):
            self.open_call(code, caller=sys._getframe(1).f_back)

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
        Close the innermost open call of *code* when it returns or yields.
        """
        if not self.is_project_code(code):
            return MONITORING.DISABLE
        self.close_call(code, value)
        return None

    def unwound(self, code: CodeType, offset: int, exception: BaseException) -> None:
        """
        Close the innermost open call of *code* when an exception leaves it.

        .. note:: The event cannot be disabled, so code outside the source roots is
            skipped on every exception leaving it.
        """
        if self.is_project_code(code):
            self.close_call(code, None)

    def close_call(self, code: CodeType, value: object) -> None:
        """
        Close the innermost open call of *code*, keeping what it returned when that is a
        truth value.
        """
        while self.open_calls:
            record = self.open_calls.pop()
            if record is None and self.is_part_of_caller(code):
                return
            if record is not None and record.code is code:
                if isinstance(value, bool):
                    record.returned_truth = value
                return

    @staticmethod
    def is_part_of_caller(code: CodeType) -> bool:
        """
        :return: Whether *code* has no dotted path of its own, so its calls are recorded
            below the call it runs in.
        """
        return UNADDRESSABLE_SCOPE_OPENING in code.co_qualname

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
        Record calls while the block runs; the monitoring tool is freed however the
        block ends.
        """
        tool = next(tool for tool in range(6) if MONITORING.get_tool(tool) is None)
        events = MONITORING.events
        MONITORING.use_tool_id(tool, TOOL_NAME)
        with ExitStack() as release:
            release.callback(MONITORING.free_tool_id, tool)
            release.callback(MONITORING.set_events, tool, events.NO_EVENTS)
            for event in (events.PY_START, events.PY_RESUME):
                MONITORING.register_callback(tool, event, self.started)
            MONITORING.register_callback(tool, events.PY_THROW, self.thrown_into)
            for event in (events.PY_RETURN, events.PY_YIELD):
                MONITORING.register_callback(tool, event, self.ended)
            MONITORING.register_callback(tool, events.PY_UNWIND, self.unwound)
            MONITORING.set_events(
                tool,
                events.PY_START
                | events.PY_RESUME
                | events.PY_THROW
                | events.PY_RETURN
                | events.PY_YIELD
                | events.PY_UNWIND,
            )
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
        flow = example.flow()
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
            flow_path=Path(run_code.co_filename),
            flow_class=type(flow).__qualname__,
            run=replace(self.traced(run), caller_path=None, call_line=None).folded(),
        )

    def traced(self, record: CallRecord) -> TracedCall:
        """
        :return: *record* and the calls below it, as their traced tree.
        """
        path = Path(record.code.co_filename)
        return TracedCall(
            function=f"{self.module_of(path)}.{record.code.co_qualname}",
            path=path,
            qualified_name=record.code.co_qualname,
            caller_path=record.caller_path,
            call_line=record.call_line,
            returned_truth=record.returned_truth,
            calls=tuple(self.traced(call) for call in record.calls),
        )

    def module_of(self, path: Path) -> str:
        """
        :return: The dotted name of the module *path* holds, below its source root.
        """
        resolved = path.resolve()
        root = next(
            root
            for root in self.source_roots
            if resolved.is_relative_to(root.resolve())
        )
        parts = resolved.relative_to(root.resolve()).with_suffix("").parts
        return ".".join(part for part in parts if part != INITIALISER) or parts[0]


@dataclass(frozen=True)
class FlowTracing:
    """
    Traces one flow example in a process of its own, with a pinned hash seed.
    """

    example: str
    """
    The example, as ``<module>:<class>``.
    """

    source_roots: tuple[Path, ...]
    """
    The directories holding the project's own code.
    """

    def traced(self) -> FlowTrace:
        """
        :return: The example's traced run.
        :raises FlowTraceFailed: If the tracing process fails.
        """
        environment = dict(os.environ)
        environment[TracingVariable.HASH_SEED] = PINNED_HASH_SEED
        environment[TracingVariable.PATH] = os.pathsep.join(
            [str(root) for root in self.source_roots]
            + [path for path in [environment.get(TracingVariable.PATH)] if path]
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
                example=self.example,
                exit_status=completed.returncode,
                error_output=completed.stderr,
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
