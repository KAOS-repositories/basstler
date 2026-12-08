"""
The fork pull request a mirror command is pointed at.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from basstler.git.branch import Branch
from basstler.github.client import GitHubReader
from basstler.github.repository import PullRequestReference, Repository
from basstler.github.rest_models import PullRequestNumber
from basstler.upstream_reviews.exceptions import ForkPullRequestNotFound

# %% the target


class ForkPullRequestTarget(ABC):
    """
    A fork pull request a command names, by its number or as the open one of its branch.
    """

    @abstractmethod
    def find(self, github: GitHubReader) -> PullRequestReference:
        """
        :param github: What lists the fork's pull requests.
        :return: The fork pull request.
        :raises ForkPullRequestNotFound: If it does not exist.
        """

    @staticmethod
    def from_command_line(
        fork: Repository, pull_request: int | None, branch: str | None
    ) -> ForkPullRequestTarget:
        """
        :param fork: The fork the pull request is opened on.
        :param pull_request: The pull request's number, preferred when given.
        :param branch: The fork branch whose open pull request is meant.
        :return: The target the options name.
        :raises ForkPullRequestNotFound: If they name neither.
        """
        if pull_request is not None:
            return NumberedForkPullRequest(PullRequestReference(fork, pull_request))
        if branch is None:
            raise ForkPullRequestNotFound(None, fork)
        return OpenPullRequestOfBranch(Branch(fork, branch))


@dataclass(frozen=True)
class NumberedForkPullRequest(ForkPullRequestTarget):
    """
    A fork pull request named by its number.
    """

    pull_request: PullRequestReference
    """
    The pull request.
    """

    def find(self, github: GitHubReader) -> PullRequestReference:
        return self.pull_request


@dataclass(frozen=True)
class OpenPullRequestOfBranch(ForkPullRequestTarget):
    """
    The open pull request of a fork branch.
    """

    branch: Branch[Repository]
    """
    The fork branch the pull request is opened from.
    """

    def find(self, github: GitHubReader) -> PullRequestReference:
        listed = github.get_entries(
            self.branch.repository.open_pull_requests_from_branch_path(self.branch.name)
        )
        if not listed:
            raise ForkPullRequestNotFound(self.branch, self.branch.repository)
        return PullRequestReference(
            self.branch.repository, PullRequestNumber.from_json(listed[0]).number
        )
