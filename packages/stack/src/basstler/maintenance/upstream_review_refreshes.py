"""
Choosing the fork pull requests whose mirrored upstream review a pass asks to refresh:
each branch it pushed while it has an upstream pull request, and each whose upstream
pull request it newly found.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from basstler.github.branch_pull_request import BranchPullRequest
from basstler.maintenance.restack_steps import BranchOutcome, RestackOutcome
from basstler.maintenance.upstream_pull_request_synchronization import (
    UpstreamPullRequestSynchronizationAction,
    UpstreamPullRequestSynchronizationChange,
)
from basstler.stack.model import Stack

# %% choosing what to refresh


@dataclass(frozen=True)
class UpstreamReviewRefreshSelection:
    """
    The fork pull requests of one stack whose upstream review has changed by what a pass
    did.
    """

    stack: Stack
    """
    The stack the pass worked on, which knows each branch's upstream pull request.
    """

    def pushed(self, branches: Iterable[str]) -> list[BranchPullRequest]:
        """
        :param branches: The branches the pass pushed to the fork.
        :return: The pull request of each one that has an upstream pull request, whose
            checks start again on the push.
        """
        pushed = set(branches)
        return [
            BranchPullRequest(branch.name, branch.pull_request_number)
            for branch in self.stack.branches
            if branch.name in pushed and branch.upstream_pull_request is not None
        ]

    def restacked(self, outcomes: Iterable[BranchOutcome]) -> list[BranchPullRequest]:
        """
        :param outcomes: What became of each branch the restack planned.
        :return: :meth:`pushed` over the branches the restack pushed.
        """
        return self.pushed(
            outcome.branch
            for outcome in outcomes
            if outcome.outcome is RestackOutcome.PUSHED
        )

    @staticmethod
    def contributed(
        changes: Iterable[UpstreamPullRequestSynchronizationChange],
    ) -> list[BranchPullRequest]:
        """
        :param changes: The writes that brought each fork pull request's record of its
            upstream review in step.
        :return: The pull request of each branch whose open upstream pull request was
            newly found.
        """
        found = {
            UpstreamPullRequestSynchronizationAction.LABEL_ADDED,
            UpstreamPullRequestSynchronizationAction.LINK_WRITTEN,
        }
        return [
            BranchPullRequest(change.branch, change.pull_request_number)
            for change in changes
            if change.action in found
        ]
