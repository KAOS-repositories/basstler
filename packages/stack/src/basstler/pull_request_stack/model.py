"""
A stack of pull requests, as their bases on GitHub describe it.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.github.repository import Repository
from basstler.github.rest_models import RestPullRequestSummary

# %% one pull request of the stack


@dataclass(frozen=True)
class StackedPullRequest:
    """
    An open pull request of the stack, and the merged pull requests between it and the
    branch it builds on.
    """

    pull_request: RestPullRequestSummary
    """
    The open pull request, whose head is a branch of the stack's repository.
    """

    landed_bases: tuple[RestPullRequestSummary, ...] = ()
    """
    The merged pull requests opened from its base and from what that base merged into,
    nearest first; empty when its base is still open or is the stack's root.
    """

    @property
    def branch(self) -> str:
        """
        :return: The branch the pull request is opened from.
        """
        return self.pull_request.head.name

    @property
    def number(self) -> int:
        """
        :return: The pull request's number.
        """
        return self.pull_request.number

    @property
    def parent(self) -> str:
        """
        :return: The branch its work builds on: its base, or where that base landed.
        """
        if not self.landed_bases:
            return self.pull_request.base.name
        return self.landed_bases[-1].base.name

    @property
    def work_start(self) -> str | None:
        """
        :return: The commit its own work follows when its base landed, the head its
            base's pull request merged at; ``None`` while its base has not landed.
        """
        if not self.landed_bases:
            return None
        return self.landed_bases[0].head.commit


# %% the stack as printed


@dataclass(frozen=True)
class StackedBranch:
    """
    One pull request of a stack as a command prints it.
    """

    branch: str
    """
    The branch it is opened from.
    """

    pull_request_number: int
    """
    Its number.
    """

    base: str
    """
    The branch it merges into on GitHub.
    """

    parent: str
    """
    The branch its work builds on, which differs from :attr:`base` once that landed.
    """


@dataclass(frozen=True)
class StackOverview:
    """
    A stack as a command prints it.
    """

    repository: str
    """
    The repository's ``owner/name``.
    """

    root: str
    """
    The branch the stack builds on.
    """

    branches: tuple[StackedBranch, ...]
    """
    Its pull requests, each after the one it builds on.
    """

    other_repository_pull_requests: tuple[int, ...]
    """
    The numbers of the pull requests onto it from another repository's branches.
    """


# %% the stack


@dataclass(frozen=True)
class PullRequestStack:
    """
    The open pull requests stacked on one pull request opened onto the stack's root.
    """

    repository: Repository
    """
    The repository the pull requests are opened on and their branches live in.
    """

    root: str
    """
    The branch the stack's bottom pull request builds on, which no open or merged pull
    request is opened from.
    """

    pull_requests: tuple[StackedPullRequest, ...]
    """
    The stack's pull requests, each after the one it builds on.
    """

    other_repository_pull_requests: tuple[RestPullRequestSummary, ...] = ()
    """
    The open pull requests onto a branch of the stack from a branch of another
    repository, which the stack cannot push to.
    """

    def children_of(self, branch: str) -> tuple[StackedPullRequest, ...]:
        """
        :param branch: A branch of the stack, or its root.
        :return: The pull requests building on it directly.
        """
        return tuple(
            pull_request
            for pull_request in self.pull_requests
            if pull_request.parent == branch
        )

    def tracks(self, branch: str) -> bool:
        """
        :param branch: A branch name.
        :return: Whether an open pull request of the stack is opened from it.
        """
        return any(pull_request.branch == branch for pull_request in self.pull_requests)

    def overview(self) -> StackOverview:
        """
        :return: The stack as a command prints it.
        """
        return StackOverview(
            self.repository.full_name,
            self.root,
            tuple(
                StackedBranch(
                    pull_request.branch,
                    pull_request.number,
                    pull_request.pull_request.base.name,
                    pull_request.parent,
                )
                for pull_request in self.pull_requests
            ),
            tuple(
                pull_request.number
                for pull_request in self.other_repository_pull_requests
            ),
        )
