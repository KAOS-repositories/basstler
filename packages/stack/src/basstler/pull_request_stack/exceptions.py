"""
The errors reading or restacking a pull request stack ends with.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.class_property import classproperty
from basstler.exit_codes import StackExitCode
from basstler.git.branch import Branch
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

    branch: Branch[Repository]
    """
    The branch asked for, of the repository searched.
    """

    def error_message(self) -> str:
        return (
            f"no open pull request of {self.branch.repository} is opened from "
            f"{self.branch.name}"
        )

    def suggest_correction(self) -> str:
        return (
            "Name a branch an open pull request is opened from, or the open pull "
            "request's number."
        )


@dataclass
class CyclicBasesError(StackError, ValueError):
    """
    Raised when following pull request bases down from a branch reaches one branch
    twice.
    """

    @classproperty
    def exit_code(cls) -> StackExitCode:
        return StackExitCode.USAGE

    branch: Branch[Repository]
    """
    The branch reached twice, of the repository whose pull requests form the cycle.
    """

    def error_message(self) -> str:
        return (
            f"the bases of {self.branch.repository}'s pull requests lead from "
            f"{self.branch.name} back to it"
        )

    def suggest_correction(self) -> str:
        return "Change the base of one pull request in the cycle on GitHub."
