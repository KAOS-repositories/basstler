"""
The fork pull request a mirror command is pointed at.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.github.client import GitHubReader
from basstler.github.repository import HasRepository
from basstler.github.rest_models import PullRequestNumber
from basstler.upstream_reviews.exceptions import ForkPullRequestNotFound

# %% the target


@dataclass(frozen=True)
class ForkPullRequestTarget(HasRepository):
    """
    A fork pull request, named by its number or as the open one of its branch.
    """

    pull_request: int | None
    """
    The fork pull request's number, ``None`` to look it up by :attr:`branch`.
    """

    branch: str | None
    """
    The fork branch whose open pull request is meant, when no number is given.
    """

    def number(self, github: GitHubReader) -> int:
        """
        :param github: What lists the fork's pull requests.
        :return: The fork pull request's number.
        :raises ForkPullRequestNotFound: If neither a number nor a branch is named, or
            the branch has no open pull request.
        """
        if self.pull_request is not None:
            return self.pull_request
        if self.branch is None:
            raise ForkPullRequestNotFound(None, self.repository)
        listed = github.get_entries(
            self.repository.open_pull_requests_from_branch_path(self.branch)
        )
        if not listed:
            raise ForkPullRequestNotFound(self.branch, self.repository)
        return PullRequestNumber.from_json(listed[0]).number
