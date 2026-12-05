"""
The errors reading and tracing a flow can end in.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from basstler.exceptions import DataclassException

# %% errors


@dataclass
class FlowNotDefined(DataclassException):
    """
    Raised when a file defines no flow class of the name asked for.
    """

    class_name: str
    """
    The flow class's qualified name.
    """

    path: Path
    """
    The file searched.
    """

    def error_message(self) -> str:
        return f"{self.path} defines no flow {self.class_name}."

    def suggest_correction(self) -> str:
        return (
            "Name a class that subclasses basstler.flows.construct.Flow, as Python "
            "qualifies it, in the file its example's flow is defined in."
        )


@dataclass
class FlowRunInherited(DataclassException):
    """
    Raised when a flow class takes its run from a class it extends instead of defining
    its own.
    """

    class_name: str
    """
    The flow class's qualified name.
    """

    path: Path
    """
    The file defining the flow class.
    """

    def error_message(self) -> str:
        return (
            f"The flow {self.class_name} in {self.path} does not define run itself; "
            "a flow's steps are read from its own run."
        )

    def suggest_correction(self) -> str:
        return (
            f"Define run in {self.class_name}, calling the steps in the order the flow "
            "takes them, or trace the flow that defines the run instead."
        )


@dataclass
class FlowNotDescribed(DataclassException):
    """
    Raised when a flow's docstrings leave out a part its flow file needs.
    """

    class_name: str
    """
    The flow class's qualified name.
    """

    missing: tuple[str, ...]
    """
    The parts left out: a field of the flow's docstring, its summary, its steps, or a
    step's summary.
    """

    def error_message(self) -> str:
        return f"The flow {self.class_name} does not state {', '.join(self.missing)}."

    def suggest_correction(self) -> str:
        return (
            "Give the flow class a docstring opening with a summary and listing "
            ":input: and :output:, mark at least one method its run calls with @step, "
            "and give each step a docstring."
        )


@dataclass
class FlowTraceFailed(DataclassException):
    """
    Raised when running a flow example to trace it fails.
    """

    example: str
    """
    The example, as ``<module>:<class>``.
    """

    exit_status: int
    """
    The status the tracing process exited with.
    """

    error_output: str
    """
    What the tracing process wrote to standard error.
    """

    def error_message(self) -> str:
        return (
            f"Tracing {self.example} exited with status {self.exit_status}:\n"
            f"{self.error_output}"
        )

    def suggest_correction(self) -> str:
        return (
            "Run the example as a test first; it must run in the interpreter "
            "running basstler, with the project installed or on its source roots."
        )


@dataclass
class NoMonitoringToolFree(DataclassException):
    """
    Raised when every tool :mod:`sys.monitoring` offers is taken, so no run can be
    recorded.
    """

    tools: dict[int, str]
    """
    The name each tool is taken by, by its number.
    """

    def error_message(self) -> str:
        taken = ", ".join(f"{tool}: {name}" for tool, name in self.tools.items())
        return f"Every sys.monitoring tool is taken ({taken})."

    def suggest_correction(self) -> str:
        return (
            "Trace without a debugger, profiler or coverage tool attached, or free one "
            "of the tools above."
        )


@dataclass
class FlowRunNotTraced(DataclassException):
    """
    Raised when an example never ran its flow's run method, so there is nothing to
    trace.
    """

    example: str
    """
    The example, as ``<module>:<class>``.
    """

    run_function: str
    """
    The run method looked for, as its dotted name.
    """

    def error_message(self) -> str:
        return f"{self.example} never called {self.run_function}."

    def suggest_correction(self) -> str:
        return (
            "Have the example's run call the run method of the flow it was given, and "
            "list the directory holding the flow's module as a source root."
        )
