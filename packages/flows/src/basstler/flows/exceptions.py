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
class FlowSourceIncomplete(DataclassException, ValueError):
    """
    Raised when a flow's source lacks a part its flow file is read from.
    """

    class_name: str
    """
    The flow class's qualified name.
    """

    path: Path
    """
    The file the flow was read from.
    """

    missing: tuple[str, ...]
    """
    The parts it lacks, each a :class:`~basstler.flows.flow_parts.FlowPart` or a step's
    summary naming the step.
    """

    def error_message(self) -> str:
        return (
            f"The flow {self.class_name} in {self.path} lacks "
            f"{', '.join(self.missing)}."
        )

    def suggest_correction(self) -> str:
        return (
            "Define the flow class in that file, subclassing "
            "basstler.flows.construct.Flow, with a run of its own calling its steps in "
            "order. Open its docstring with a summary, describe the run's input with "
            ":param: and its output with :return:, mark at least one method the run "
            "calls with @step, and give each step a docstring."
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
    status and :attr:`detail` what it wrote.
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

    source_root_flag: str
    """
    The command-line flag that gives a source root.
    """

    def error_message(self) -> str:
        return (
            f"The lines the suite runs were to be written to {self.output}, but no "
            "source root was given."
        )

    def suggest_correction(self) -> str:
        return (
            f"Give {self.source_root_flag} once for every directory holding the "
            "project's own code."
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
