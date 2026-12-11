"""
A repository's pull requests, listed the way GitHub's REST API lists them, for the
stack's reader and restack to read.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import count
from typing import Any

from basstler.git.branch import Branch
from basstler.github.git_objects import GitObject, GitReference
from basstler.github.repository import Repository
from basstler.github.repository_access import PullRequestListState
from basstler.github.rest_models import PullRequestEnd, RestPullRequestSummary
from basstler.github.states import RestPullRequestState

from basstler_testing.github.recorded_client import RecordedGitHubClient

# %% the repositories

STACK_REPOSITORY = Repository("a-fork-owner", "a-fork")
"""
The repository the stack's pull requests are opened on; :class:`ForkCheckout`'s fork.
"""

OTHER_REPOSITORY = Repository("another-owner", "a-fork")
"""
A repository whose branches the stack cannot push to.
"""

MERGE_TIME = "2026-12-01T12:00:00Z"
"""
When a merged pull request merged.
"""


def stack_branch(name: str) -> Branch[Repository]:
    """
    :param name: A branch name.
    :return: That branch of :data:`STACK_REPOSITORY`.
    """
    return Branch(STACK_REPOSITORY, name)


# %% the listings


@dataclass
class ListedPullRequests:
    """
    The pull requests of :data:`STACK_REPOSITORY`, answered for every listing by head or
    base branch the stack's reader asks for.
    """

    pull_requests: list[RestPullRequestSummary] = field(default_factory=list)
    """
    Every pull request, open and closed.
    """

    numbers: count = field(default_factory=lambda: count(1))
    """
    The numbers new pull requests take.
    """

    branch_tips: dict[str, str] = field(default_factory=dict)
    """
    The commit each branch the repository still has is at; a branch absent here is
    deleted.
    """

    def open(
        self,
        head: str,
        base: str,
        head_commit: str = "0" * 40,
        head_repository: Repository = STACK_REPOSITORY,
    ) -> RestPullRequestSummary:
        """
        :param head: The branch it is opened from.
        :param base: The branch it merges into.
        :param head_commit: The commit its head points at.
        :param head_repository: The repository its head branch lives in.
        :return: The new open pull request.
        """
        return self._added(head, base, head_commit, head_repository, merged=False)

    def merged(
        self, head: str, base: str, head_commit: str = "0" * 40
    ) -> RestPullRequestSummary:
        """
        :param head: The branch it was opened from.
        :param base: The branch it merged into.
        :param head_commit: The commit its head pointed at when it merged.
        :return: The new merged pull request.
        """
        return self._added(head, base, head_commit, STACK_REPOSITORY, merged=True)

    def _added(
        self,
        head: str,
        base: str,
        head_commit: str,
        head_repository: Repository,
        merged: bool,
    ) -> RestPullRequestSummary:
        """
        :return: A new pull request, added to :attr:`pull_requests`.
        """
        number = next(self.numbers)
        pull_request = RestPullRequestSummary(
            number=number,
            web_url=STACK_REPOSITORY.pull_request_url(number),
            head=PullRequestEnd(head_repository, head, head_commit),
            base=PullRequestEnd(STACK_REPOSITORY, base, "0" * 40),
            title=f"Work on {head}",
            state=RestPullRequestState.CLOSED if merged else RestPullRequestState.OPEN,
            merged_at=MERGE_TIME if merged else None,
        )
        self.pull_requests.append(pull_request)
        return pull_request

    def client(self, *unnamed_branches: str) -> RecordedGitHubClient:
        """
        :param unnamed_branches: Branches no pull request names, listed as having none.
        :return: A client answering every listing by a branch the pull requests name,
            and every pull request read by its number.
        """
        branches = {
            end.name
            for pull_request in self.pull_requests
            for end in (pull_request.head, pull_request.base)
        } | set(unnamed_branches)
        pages = {}
        for name in branches:
            branch = Branch(STACK_REPOSITORY, name)
            for listing in (PullRequestListState.OPEN, PullRequestListState.CLOSED):
                pages[listing.path_from(branch)] = [self._listed_from(listing, branch)]
                pages[listing.path_onto(branch)] = [self._listed_onto(listing, branch)]
        for name in branches:
            branch = Branch(STACK_REPOSITORY, name)
            pages[STACK_REPOSITORY.matching_branch_references_path(branch)] = [
                [
                    GitReference(
                        name=branch.reference,
                        target=GitObject(object_hash=self.branch_tips[name]),
                    ).to_json()
                ]
                if name in self.branch_tips
                else []
            ]
        responses = {
            STACK_REPOSITORY.pull_request_path(pull_request.number): (
                pull_request.to_json()
            )
            for pull_request in self.pull_requests
        }
        return RecordedGitHubClient(responses=responses, pages=pages)

    def _listed_from(
        self, listing: PullRequestListState, branch: Branch[Repository]
    ) -> list[dict[str, Any]]:
        """
        :return: The pull requests in *listing*'s states opened from *branch*, as
            GitHub's listing answers with them.
        """
        return [
            pull_request.to_json()
            for pull_request in self.pull_requests
            if pull_request.state in listing.states
            and pull_request.head.branch == branch
        ]

    def _listed_onto(
        self, listing: PullRequestListState, branch: Branch[Repository]
    ) -> list[dict[str, Any]]:
        """
        :return: The pull requests in *listing*'s states merging into *branch*, as
            GitHub's listing answers with them.
        """
        return [
            pull_request.to_json()
            for pull_request in self.pull_requests
            if pull_request.state in listing.states
            and pull_request.base.branch == branch
        ]
