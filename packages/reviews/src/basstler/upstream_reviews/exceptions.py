"""
Every error reading an upstream pull request can end in, whichever way it is read.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass

from basstler.git.branch import Branch
from basstler.github.exceptions import UpstreamReadError
from basstler.github.repository import Repository
from basstler.upstream_reviews.action.branch import ActionBranch, ActionFile

# %% errors


@dataclass
class GitHubCommandFailed(UpstreamReadError):
    """
    Raised when the ``gh`` invocation itself exits non-zero.
    """

    executable: str
    """
    The command that was run.
    """

    exit_code: int
    """
    The status it exited with.
    """

    error_output: str
    """
    Whatever it wrote to standard error.
    """

    def error_message(self) -> str:
        return f"{self.executable} exited {self.exit_code}: {self.error_output}"

    def suggest_correction(self) -> str:
        return (
            "Check that gh is installed and logged in with read access to the "
            "upstream: gh auth status"
        )


@dataclass
class UpstreamPullRequestNotFound(UpstreamReadError):
    """
    Raised when a branch has no pull request open on the upstream.
    """

    branch: str
    """
    The fork branch that was looked up.
    """

    upstream: Repository
    """
    The repository that was searched.
    """

    fork_owner: str
    """
    The owner whose head branches were being claimed.
    """

    def error_message(self) -> str:
        return (
            f"no pull request on {self.upstream} has head "
            f"'{self.fork_owner}:{self.branch}'"
        )

    def suggest_correction(self) -> str:
        return (
            "The branch has most likely not been promoted upstream yet; read it once "
            "its upstream pull request is open"
        )


# %% reading through the fork's Action


class ActionUnavailable(UpstreamReadError, ABC):
    """
    Raised when the fork's Action cannot answer at all, as opposed to answering that the
    read failed.
    """


@dataclass
class ActionNotInstalled(ActionUnavailable):
    """
    Raised when a read is requested from a fork whose Action branch does not exist.
    """

    remote: str
    """
    The remote that was looked at.
    """

    def error_message(self) -> str:
        return f"'{self.remote}' has no {ActionBranch.NAME} branch"

    def suggest_correction(self) -> str:
        return f"Install it with {ActionBranch.install_command}"


@dataclass
class ActionRunNotStarted(ActionUnavailable):
    """
    Raised when GitHub started no run for the pushed request.
    """

    fork: Repository | None
    """
    The fork whose Actions were to run it, when its remote names one.
    """

    waited: int
    """
    How many seconds passed without one.
    """

    def error_message(self) -> str:
        return f"no run started within {self.waited} s of the request"

    def suggest_correction(self) -> str:
        actions = f"{self.fork.url}/actions" if self.fork else "the fork's Actions page"
        return (
            "Actions are most likely disabled on the fork, as GitHub starts every "
            f"fork - enable them at {actions}"
        )


@dataclass
class ActionResultMissing(ActionUnavailable):
    """
    Raised when no run answered the request in time.
    """

    request_identifier: str
    """
    The request no result answered.
    """

    fork: Repository | None
    """
    The fork whose Actions were to run it, when its remote names one.
    """

    waited: int
    """
    How many seconds were spent waiting.
    """

    def error_message(self) -> str:
        return f"no result for request {self.request_identifier} after {self.waited} s"

    def suggest_correction(self) -> str:
        actions = f"{self.fork.url}/actions" if self.fork else "the fork's Actions page"
        return (
            "Either Actions are disabled on the fork (a fork starts with them off - "
            f"enable them at {actions}), or the run failed: see "
            f"{actions}/workflows/{ActionFile.WORKFLOW.file_name}"
        )


@dataclass
class ActionRunFailed(UpstreamReadError):
    """
    Raised when the run answered the request with an error rather than a recording.
    """

    error: str
    """
    What the run reported.
    """

    def error_message(self) -> str:
        return f"the Action could not read the upstream: {self.error}"

    def suggest_correction(self) -> str:
        return ""


@dataclass
class MirrorNotInstalled(ActionUnavailable):
    """
    Raised when a refresh is asked of a fork whose Action branch is missing or predates
    the mirror.
    """

    remote: str
    """
    The remote that was looked at.
    """

    def error_message(self) -> str:
        return (
            f"'{self.remote}' has no {ActionBranch.NAME} branch carrying "
            f"{ActionFile.MIRROR_WORKFLOW.file_name}"
        )

    def suggest_correction(self) -> str:
        return f"Install it with {ActionBranch.install_command}"


@dataclass
class ForkPullRequestNotFound(UpstreamReadError):
    """
    Raised when no fork pull request to mirror onto is named, or a branch has no open
    one.
    """

    branch: Branch[Repository] | None
    """
    The fork branch that was looked up, ``None`` when neither it nor a number was named.
    """

    fork: Repository
    """
    The repository that was searched.
    """

    def error_message(self) -> str:
        if self.branch is None:
            return f"no pull request on {self.fork} was named"
        return f"'{self.branch.name}' has no open pull request on {self.fork}"

    def suggest_correction(self) -> str:
        return "Name the fork pull request by its number, or open one for the branch"
