"""
Reading a stack from the bases of one repository's pull requests through the REST API.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from basstler.git.branch import Branch
from basstler.github.client import GitHubReader
from basstler.github.git_objects import GitReference
from basstler.github.repository import PullRequestReference, Repository
from basstler.github.repository_access import PullRequestListState
from basstler.github.rest_models import RestPullRequestSummary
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
    Each listing read so far, by its REST path, so one read asks GitHub for it once.
    """

    def read_from_pull_request(
        self, pull_request: PullRequestReference
    ) -> PullRequestStack:
        """
        :param pull_request: An open pull request of :attr:`repository`.
        :return: The stack it belongs to.
        """
        summary = RestPullRequestSummary.from_json(
            self.client.get(self.repository.pull_request_path(pull_request.number))
        )
        return self.read_from_branch(summary.head)

    def read_from_branch(self, branch: Branch[Repository]) -> PullRequestStack:
        """
        :param branch: A branch an open pull request of :attr:`repository` is opened
            from.
        :return: The stack it belongs to.
        :raises BranchWithoutOpenPullRequestError: If no open pull request is.
        :raises CyclicBasesError: If following the bases below it reaches a branch twice.
        """
        opened = self._open_from(branch)
        if opened is None:
            raise BranchWithoutOpenPullRequestError(branch)
        bottom = self._with_landed_bases(self._bottom_below(opened))
        stacked = [bottom]
        others = []
        for pull_request in stacked:
            for child in self._building_on(pull_request.role_taker.head):
                if child.head.repository != self.repository:
                    others.append(child)
                else:
                    stacked.append(self._with_landed_bases(child))
        return PullRequestStack(
            self.repository, bottom.parent, tuple(stacked), tuple(others)
        )

    def _bottom_below(
        self, pull_request: RestPullRequestSummary
    ) -> RestPullRequestSummary:
        """
        :param pull_request: An open pull request.
        :return: The lowest open pull request it builds on, itself when it builds on none.
        :raises CyclicBasesError: If following its bases reaches a branch twice.
        """
        bottom = pull_request
        visited = {pull_request.head.name}
        branch: Branch[Repository] = pull_request.base
        while branch.name not in visited:
            visited.add(branch.name)
            opened = self._open_from(branch)
            if opened is not None:
                bottom = opened
                branch = opened.base
                continue
            landed = self._landed_from(branch)
            if landed is None:
                return bottom
            branch = landed.base
        raise CyclicBasesError(branch)

    def _with_landed_bases(
        self, pull_request: RestPullRequestSummary
    ) -> StackedPullRequest:
        """
        :param pull_request: An open pull request.
        :return: It, with the merged pull requests between it and the branch its work
            builds on.
        """
        landed_bases: list[RestPullRequestSummary] = []
        branch: Branch[Repository] = pull_request.base
        while self._open_from(branch) is None:
            landed = self._landed_from(branch)
            if landed is None:
                break
            landed_bases.append(landed)
            branch = landed.base
        return StackedPullRequest(
            role_taker=pull_request, landed_bases=tuple(landed_bases)
        )

    def _building_on(
        self, branch: Branch[Repository], visited: frozenset[str] = frozenset()
    ) -> list[RestPullRequestSummary]:
        """
        :param branch: A branch.
        :param visited: The names of the branches whose landed heads led here, never read
            again.
        :return: The open pull requests onto it, and onto every branch that landed in
            it without an open pull request of its own.
        """
        building_on = list(self._listing(PullRequestListState.OPEN.path_onto(branch)))
        for merged in self._listing(PullRequestListState.CLOSED.path_onto(branch)):
            head = merged.head
            if (
                head.repository != self.repository
                or head.name in visited
                or self._open_from(head) is not None
            ):
                continue
            landed = self._landed_from(head)
            if landed is not None and landed.number == merged.number:
                building_on += self._building_on(head, visited | {branch.name})
        return building_on

    def _open_from(self, branch: Branch[Repository]) -> RestPullRequestSummary | None:
        """
        :param branch: A branch of :attr:`repository`.
        :return: The open pull request opened from it, ``None`` when there is none.
        """
        return next(
            iter(self._listing(PullRequestListState.OPEN.path_from(branch))), None
        )

    def _landed_from(self, branch: Branch[Repository]) -> RestPullRequestSummary | None:
        """
        :param branch: A branch of :attr:`repository`.
        :return: The pull request from it that merged last, while the branch is deleted
            or still at the head it merged at; ``None`` otherwise.
        """
        merged = [
            pull_request
            for pull_request in self._listing(
                PullRequestListState.CLOSED.path_from(branch)
            )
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
            if reference.name == branch.reference
        ]
        if tips and tips[0] != landed.head.commit:
            return None
        return landed

    def _listing(self, path: str) -> list[RestPullRequestSummary]:
        """
        :param path: A REST path listing pull requests.
        :return: The pull requests it lists.
        """
        if path not in self.listings:
            self.listings[path] = [
                RestPullRequestSummary.from_json(entry)
                for entry in self.client.get_entries(path)
            ]
        return self.listings[path]
