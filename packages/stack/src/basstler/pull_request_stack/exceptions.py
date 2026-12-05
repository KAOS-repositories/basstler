"""
The errors reading or restacking a pull request stack ends with.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.class_property import classproperty
from basstler.exit_codes import StackExitCode
from basstler.github.repository import Repository
from basstler.stack.exceptions import StackError

# %% reading a stack


@dataclass
class BranchWithoutOpenPullRequestError(StackError, LookupError):
    """
    Raised when a stack is asked for by a branch no open pull request is opened from.
    """

    @classproperty
    def exit_code(cls) -> StackExitCode:
        return StackExitCode.USAGE

    repository: Repository
    """
    The repository searched.
    """
    branch: str
    """
    The branch asked for.
    """

    def error_message(self) -> str:
        return f"no open pull request of {self.repository} is opened from {self.branch}"

    def suggest_correction(self) -> str:
        return (
            "Name a branch an open pull request is opened from, or the open pull "
            "request's number."
        )


@dataclass
class CyclicBasesError(StackError, ValueError):
    """
    Raised when following pull request bases down from a branch reaches it again.
    """

    @classproperty
    def exit_code(cls) -> StackExitCode:
        return StackExitCode.USAGE

    repository: Repository
    """
    The repository whose pull requests form the cycle.
    """
    branch: str
    """
    The branch reached twice.
    """

    def error_message(self) -> str:
        return (
            f"the bases of {self.repository}'s pull requests lead from {self.branch} "
            f"back to it"
        )

    def suggest_correction(self) -> str:
        return "Change the base of one pull request in the cycle on GitHub."
