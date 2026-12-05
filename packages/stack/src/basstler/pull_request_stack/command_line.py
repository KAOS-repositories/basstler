"""
The ``basstler stack`` commands: printing a stack read from its pull requests' bases,
and restacking it.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Annotated

from cyclopts import App, Group, Parameter
from cyclopts.validators import LimitedChoice

from basstler.exit_codes import StackExitCode
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubRestClient
from basstler.github.repository import Repository
from basstler.pull_request_stack.command_names import StackCommand
from basstler.pull_request_stack.model import PullRequestStack
from basstler.pull_request_stack.reader import PullRequestStackReader
from basstler.pull_request_stack.restack import StackRestack
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""

# %% naming the stack


stack_name = Group(
    "Stack",
    validator=LimitedChoice(min=1, max=1),
    help="Name the stack by one of its branches or by one of its pull requests.",
)
"""
The parameters a stack is named by, exactly one of which is given.
"""


@dataclass(frozen=True)
class StackRequest:
    """
    The stack a command is asked about, and the checkout it is asked from.
    """

    branch: str | None
    """
    A branch of the stack, ``None`` when :attr:`pull_request` names it.
    """

    pull_request: int | None
    """
    A pull request of the stack, ``None`` when :attr:`branch` names it.
    """

    repository: str | None
    """
    The stack's repository as ``owner/name``, the repository of :attr:`remote` when
    ``None``.
    """

    remote: str
    """
    The remote of the current checkout holding the stack's branches.
    """

    @property
    def git(self) -> GitCommandRunner:
        """
        :return: The current checkout.
        """
        return GitCommandRunner(Path.cwd())

    def read(self, client: GitHubRestClient) -> PullRequestStack:
        """
        :param client: The client the stack is read through.
        :return: The stack.
        """
        reader = PullRequestStackReader(
            client,
            Repository.from_name_or_remote(self.repository, self.git, self.remote),
        )
        if self.pull_request is not None:
            return reader.read_from_pull_request(self.pull_request)
        return reader.read_from_branch(self.branch or "")


# %% the commands

stack_app = App(
    name=StackCommand.group,
    help="Read a stack of pull requests from their bases, and restack it.",
)
"""
The ``stack`` command group.
"""


@stack_app.command(name=StackCommand.SHOW)
def show(
    branch: Annotated[str | None, Parameter(group=stack_name)] = None,
    *,
    pull_request: Annotated[int | None, Parameter(group=stack_name)] = None,
    repository: str | None = None,
    remote: str = "origin",
) -> StackExitCode:
    """
    Print the stack a branch or pull request belongs to, as JSON.

    :param branch: A branch an open pull request of the stack is opened from.
    :param pull_request: An open pull request of the stack.
    :param repository: The stack's repository as ``owner/name``; the remote's by
        default.
    :param remote: The remote naming the stack's repository when none is given.
    :return: :attr:`StackExitCode.SUCCESS`; a failure raises instead.
    """
    request = StackRequest(branch, pull_request, repository, remote)
    stack = request.read(GitHubRestClient())
    logger.info(json.dumps(asdict(stack.overview()), indent=2))
    return StackExitCode.SUCCESS


@stack_app.command(name=StackCommand.RESTACK)
def restack(
    branch: Annotated[str | None, Parameter(group=stack_name)] = None,
    *,
    pull_request: Annotated[int | None, Parameter(group=stack_name)] = None,
    repository: str | None = None,
    remote: str = "origin",
) -> StackExitCode:
    """
    Rebase every branch of the stack a branch or pull request belongs to onto what it
    builds on, publish the branches that moved, and print what became of each as JSON.

    :param branch: A branch an open pull request of the stack is opened from.
    :param pull_request: An open pull request of the stack.
    :param repository: The stack's repository as ``owner/name``; the remote's by
        default.
    :param remote: The remote of the current checkout holding the stack's branches.
    :return: :attr:`StackExitCode.BRANCH_NEEDS_ATTENTION` when a branch was left
        behind what it builds on, :attr:`StackExitCode.SUCCESS` otherwise.
    """
    request = StackRequest(branch, pull_request, repository, remote)
    client = GitHubRestClient()
    report = StackRestack(request.read(client), request.git, remote, client).run()
    logger.info(json.dumps(asdict(report), indent=2))
    if report.needs_attention:
        return StackExitCode.BRANCH_NEEDS_ATTENTION
    return StackExitCode.SUCCESS
