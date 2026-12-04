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
    Raised when a file defines no flow class of the name asked for, or one without a
    run.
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
        return f"{self.path} defines no flow {self.class_name} with a run method."

    def suggest_correction(self) -> str:
        return (
            "Name a class that subclasses basstler.flows.construct.Flow and defines "
            "run, as Python qualifies it, in the file its example's flow is defined in."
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
