"""
The errors reading and tracing a flow can end in.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from krrood.exceptions import DataclassException

from basstler.exceptions import ExternalCallFailed

# %% errors


@dataclass
class FlowNotDefined(DataclassException, LookupError):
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
class FlowRunInherited(DataclassException, TypeError):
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
class FlowNotDescribed(DataclassException, ValueError):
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
            "Give the flow class a docstring opening with a summary, describe its run's "
            "input with :param: and its output with :return:, mark at least one method "
            "its run calls with @step, and give each step a docstring."
        )


@dataclass
class FlowTraceFailed(ExternalCallFailed):
    """
    Raised when the process tracing a flow example fails: :attr:`status` is its exit
    status and :attr:`detail` what it wrote to standard error.
    """

    example: str
    """
    The example, as ``<module>:<class>``.
    """

    @property
    def call(self) -> str:
        return f"Tracing {self.example}"

    def suggest_correction(self) -> str:
        return (
            "Run the example as a test first; it must run in the interpreter "
            "running basstler, with the project installed or on its source roots."
        )


@dataclass
class SuiteRunFailed(ExternalCallFailed):
    """
    Raised when pytest cannot run a project's test suite: :attr:`status` is its exit
    status and :attr:`detail` the end of what it wrote.
    """

    test_paths: tuple[Path, ...]
    """
    The test files and directories pytest was given.
    """

    @property
    def call(self) -> str:
        return f"Running the tests in {', '.join(map(str, self.test_paths))}"

    def suggest_correction(self) -> str:
        return (
            "Run the same pytest command yourself and fix what stops it from "
            "collecting or running the tests."
        )


@dataclass
class SuiteLinesWithoutSourceRoot(DataclassException, ValueError):
    """
    Raised when the suite's lines are to be written but no source root says which lines
    are the project's.
    """

    output: Path
    """
    The directory the lines were to be written to.
    """

    def error_message(self) -> str:
        return (
            f"The lines the suite runs were to be written to {self.output}, but no "
            "source root was given."
        )

    def suggest_correction(self) -> str:
        return (
            "Give --flows-source-root once for every directory holding the project's "
            "own code."
        )


@dataclass
class NoMonitoringToolFree(DataclassException, RuntimeError):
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
class FlowRunNotTraced(DataclassException, RuntimeError):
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
