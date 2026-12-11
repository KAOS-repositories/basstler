"""
A stack of pull requests, as their bases on GitHub describe it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from krrood.patterns.role import Role

from basstler.git.branch import Branch
from basstler.git.commit import GitCommit
from basstler.github.repository import HasRepository, Repository
from basstler.github.rest_models import RestPullRequestSummary
from basstler.json_model import JSONSerializable

# %% one pull request of the stack


@dataclass(eq=False)
class StackedPullRequest(Role[RestPullRequestSummary], JSONSerializable):
    """
    An open pull request in its place in a stack: with the merged pull requests between
    it and the branch it builds on.
    """

    landed_bases: tuple[RestPullRequestSummary, ...] = ()
    """
    The merged pull requests opened from its base and from what that base merged into,
    nearest first; empty when its base is still open or is the stack's root.
    """

    @property
    def parent(self) -> Branch[Repository]:
        """
        :return: The branch its work builds on: its base, or where that base landed.
        """
        if not self.landed_bases:
            return self.role_taker.base.branch
        return self.landed_bases[-1].base.branch

    @property
    def work_start(self) -> GitCommit | None:
        """
        :return: The commit its own work follows when its base landed, the head its
            base's pull request merged at; ``None`` while its base has not landed.
        """
        if not self.landed_bases:
            return None
        return GitCommit(self.landed_bases[0].head.commit)

    def to_json(self) -> dict[str, Any]:
        return {
            "branch": self.role_taker.head.name,
            "pull_request_number": self.role_taker.number,
            "base": self.role_taker.base.name,
            "parent": self.parent.name,
        }


# %% the stack


@dataclass(frozen=True)
class PullRequestStack(HasRepository, JSONSerializable):
    """
    The open pull requests of :attr:`repository` stacked on one pull request opened onto
    the stack's root.
    """

    root: Branch[Repository]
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

    def children_of(self, branch: Branch[Repository]) -> tuple[StackedPullRequest, ...]:
        """
        :param branch: A branch of the stack, or its root.
        :return: The pull requests building on it directly.
        """
        return tuple(
            pull_request
            for pull_request in self.pull_requests
            if pull_request.parent == branch
        )

    def tracks(self, branch: Branch[Repository]) -> bool:
        """
        :param branch: A branch of :attr:`repository`.
        :return: Whether an open pull request of the stack is opened from it.
        """
        return any(
            pull_request.role_taker.head.branch == branch
            for pull_request in self.pull_requests
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "repository": self.repository.full_name,
            "root": self.root.name,
            "branches": [pull_request.to_json() for pull_request in self.pull_requests],
            "other_repository_pull_requests": [
                pull_request.number
                for pull_request in self.other_repository_pull_requests
            ],
        }
