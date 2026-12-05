"""
Reading a stack from the bases of one repository's pull requests through the REST API.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from basstler.git.branch import Branch
from basstler.github.client import GitHubReader
from basstler.github.git_objects import GitReference
from basstler.github.repository import Repository
from basstler.github.rest_models import RestPullRequestSummary
from basstler.github.states import RestPullRequestState
from basstler.pull_request_stack.exceptions import (
    BranchWithoutOpenPullRequestError,
    CyclicBasesError,
)
from basstler.pull_request_stack.model import PullRequestStack, StackedPullRequest

# %% the reader


@dataclass
class PullRequestStackReader:
    """
    Reads the stack a branch or pull request belongs to: the open pull request onto its
    root that it builds on, and every open pull request stacked on that one.
    """

    client: GitHubReader
    """
    The client every listing is read through.
    """

    repository: Repository
    """
    The repository the stack's pull requests are opened on.
    """

    listings: dict[str, list[RestPullRequestSummary]] = field(default_factory=dict)
    """
    Each listing read so far, by its path, so one read asks GitHub for it once.
    """

    def read_from_pull_request(self, number: int) -> PullRequestStack:
        """
        :param number: An open pull request of :attr:`repository`.
        :return: The stack it belongs to.
        """
        pull_request = RestPullRequestSummary.from_json(
            self.client.get(self.repository.pull_request_path(number))
        )
        return self.read_from_branch(pull_request.head.name)

    def read_from_branch(self, branch: str) -> PullRequestStack:
        """
        :param branch: A branch an open pull request of :attr:`repository` is opened
            from.
        :return: The stack it belongs to.
        :raises BranchWithoutOpenPullRequestError: If no open pull request is.
        :raises CyclicBasesError: If the bases below it lead back to a branch.
        """
        opened = self._open_from(branch)
        if opened is None:
            raise BranchWithoutOpenPullRequestError(self.repository, branch)
        bottom = self._stacked(self._bottom_below(opened))
        stacked = [bottom]
        others = []
        for pull_request in stacked:
            for child in self._building_on(pull_request.branch):
                if child.head.repository != self.repository:
                    others.append(child)
                else:
                    stacked.append(self._stacked(child))
        return PullRequestStack(
            self.repository, bottom.parent, tuple(stacked), tuple(others)
        )

    def _bottom_below(
        self, pull_request: RestPullRequestSummary
    ) -> RestPullRequestSummary:
        """
        :param pull_request: An open pull request.
        :return: The lowest open pull request it builds on, itself when it builds on none.
        :raises CyclicBasesError: If its bases lead back to a branch.
        """
        bottom = pull_request
        visited = {pull_request.head.name}
        branch = pull_request.base.name
        while branch not in visited:
            visited.add(branch)
            opened = self._open_from(branch)
            if opened is not None:
                bottom = opened
                branch = opened.base.name
                continue
            landed = self._landed_from(branch)
            if landed is None:
                return bottom
            branch = landed.base.name
        raise CyclicBasesError(self.repository, branch)

    def _stacked(self, pull_request: RestPullRequestSummary) -> StackedPullRequest:
        """
        :param pull_request: An open pull request.
        :return: It, with the merged pull requests between it and what it builds on.
        """
        landed_bases: list[RestPullRequestSummary] = []
        branch = pull_request.base.name
        while self._open_from(branch) is None:
            landed = self._landed_from(branch)
            if landed is None:
                break
            landed_bases.append(landed)
            branch = landed.base.name
        return StackedPullRequest(pull_request, tuple(landed_bases))

    def _building_on(
        self, branch: str, visited: frozenset[str] = frozenset()
    ) -> list[RestPullRequestSummary]:
        """
        :param branch: A branch.
        :param visited: The branches whose landed heads led here, never read again.
        :return: The open pull requests onto it, and onto every branch that landed in
            it without an open pull request of its own.
        """
        building_on = list(self._listing(RestPullRequestState.OPEN, base=branch))
        for merged in self._listing(RestPullRequestState.CLOSED, base=branch):
            head = merged.head.name
            if head in visited or self._open_from(head) is not None:
                continue
            landed = self._landed_from(head)
            if landed is not None and landed.number == merged.number:
                building_on += self._building_on(head, visited | {branch})
        return building_on

    def _open_from(self, branch: str) -> RestPullRequestSummary | None:
        """
        :param branch: A branch of :attr:`repository`.
        :return: The open pull request opened from it, ``None`` when there is none.
        """
        return next(iter(self._listing(RestPullRequestState.OPEN, head=branch)), None)

    def _landed_from(self, branch: str) -> RestPullRequestSummary | None:
        """
        :param branch: A branch of :attr:`repository`.
        :return: The pull request from it that merged last, while the branch is deleted
            or still at the head it merged at; ``None`` otherwise.
        """
        merged = [
            pull_request
            for pull_request in self._listing(RestPullRequestState.CLOSED, head=branch)
            if pull_request.merged
        ]
        landed = max(
            merged, key=lambda pull_request: pull_request.merged_at or "", default=None
        )
        if landed is None:
            return None
        references = [
            GitReference.from_json(entry)
            for entry in self.client.get_entries(
                self.repository.matching_branch_references_path(branch)
            )
        ]
        tips = [
            reference.target.object_hash
            for reference in references
            if reference.name == Branch(self.repository, branch).reference
        ]
        if tips and tips[0] != landed.head.commit:
            return None
        return landed

    def _listing(
        self,
        state: RestPullRequestState,
        *,
        head: str | None = None,
        base: str | None = None,
    ) -> list[RestPullRequestSummary]:
        """
        :return: The pull requests :meth:`Repository.pull_request_listing_path` lists.
        """
        path = self.repository.pull_request_listing_path(state, head=head, base=base)
        if path not in self.listings:
            self.listings[path] = [
                RestPullRequestSummary.from_json(entry)
                for entry in self.client.get_entries(path)
            ]
        return self.listings[path]
