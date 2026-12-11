"""
The ``basstler stack`` commands: printing a stack read from its pull requests' bases,
and restacking it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from cyclopts import App, Group, Parameter
from cyclopts.validators import LimitedChoice
from krrood.adapters.json_serializer import to_json

from basstler.exit_codes import StackExitCode
from basstler.git.branch import Branch
from basstler.git.commands import GitCommandRunner
from basstler.git.remote import Remote
from basstler.github.client import GitHubReader, GitHubRestClient
from basstler.github.repository import PullRequestReference, Repository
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
    The stack a command is asked about, named by one of its branches or pull requests,
    and the remote of the current checkout holding its branches.
    """

    remote: Remote
    """
    The remote holding the stack's branches, reached from the current checkout.
    """

    member: Branch[Repository] | PullRequestReference
    """
    The branch or open pull request of the stack it is named by.
    """

    @classmethod
    def from_command_line(
        cls,
        branch_name: str | None,
        pull_request_number: int | None,
        repository_name: str | None,
        remote_name: str,
    ) -> StackRequest:
        """
        :param branch_name: A branch of the stack, ``None`` when a pull request names it.
        :param pull_request_number: A pull request of the stack, ``None`` when a branch
            names it.
        :param repository_name: The stack's repository as ``owner/name``, the repository
            of *remote_name* when ``None``.
        :param remote_name: The remote of the current checkout holding the branches.
        :return: The request.
        """
        git = GitCommandRunner(Path.cwd())
        remote = Remote(git, remote_name)
        repository = Repository.from_name_or_remote(repository_name, git, remote_name)
        if branch_name is not None:
            return cls(remote, Branch(repository, branch_name))
        return cls(remote, PullRequestReference(repository, pull_request_number))

    def read(self, client: GitHubReader) -> PullRequestStack:
        """
        :param client: The client the stack is read through.
        :return: The stack.
        """
        reader = PullRequestStackReader(client, self.member.repository)
        if isinstance(self.member, PullRequestReference):
            return reader.read_from_pull_request(self.member)
        return reader.read_from_branch(self.member)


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
    branch_name: Annotated[
        str | None, Parameter(name="BRANCH", group=stack_name)
    ] = None,
    *,
    pull_request_number: Annotated[
        int | None, Parameter(name="--pull-request", group=stack_name)
    ] = None,
    repository_name: Annotated[str | None, Parameter(name="--repository")] = None,
    remote_name: Annotated[str, Parameter(name="--remote")] = "origin",
) -> StackExitCode:
    """
    Print the stack a branch or pull request belongs to, as JSON.

    :param branch_name: A branch an open pull request of the stack is opened from.
    :param pull_request_number: An open pull request of the stack.
    :param repository_name: The stack's repository as ``owner/name``; the remote's by
        default.
    :param remote_name: The remote naming the stack's repository when none is given.
    :return: :attr:`StackExitCode.SUCCESS`; a failure raises instead.
    """
    request = StackRequest.from_command_line(
        branch_name, pull_request_number, repository_name, remote_name
    )
    stack = request.read(GitHubRestClient())
    logger.info(json.dumps(to_json(stack), indent=2))
    return StackExitCode.SUCCESS


@stack_app.command(name=StackCommand.RESTACK)
def restack(
    branch_name: Annotated[
        str | None, Parameter(name="BRANCH", group=stack_name)
    ] = None,
    *,
    pull_request_number: Annotated[
        int | None, Parameter(name="--pull-request", group=stack_name)
    ] = None,
    repository_name: Annotated[str | None, Parameter(name="--repository")] = None,
    remote_name: Annotated[str, Parameter(name="--remote")] = "origin",
) -> StackExitCode:
    """
    Rebase every branch of the stack a branch or pull request belongs to onto what it
    builds on, publish the branches that moved, and print what became of each as JSON.

    :param branch_name: A branch an open pull request of the stack is opened from.
    :param pull_request_number: An open pull request of the stack.
    :param repository_name: The stack's repository as ``owner/name``; the remote's by
        default.
    :param remote_name: The remote of the current checkout holding the stack's
        branches.
    :return: :attr:`StackExitCode.BRANCH_NEEDS_ATTENTION` when a branch was left
        behind what it builds on, :attr:`StackExitCode.SUCCESS` otherwise.
    """
    request = StackRequest.from_command_line(
        branch_name, pull_request_number, repository_name, remote_name
    )
    client = GitHubRestClient()
    report = StackRestack(request.read(client), request.remote, client).run()
    logger.info(json.dumps(to_json(report), indent=2))
    if report.needs_attention:
        return StackExitCode.BRANCH_NEEDS_ATTENTION
    return StackExitCode.SUCCESS
