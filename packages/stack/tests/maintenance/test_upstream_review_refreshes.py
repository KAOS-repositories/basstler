"""
Tests for the refreshes of mirrored upstream reviews a maintenance pass asks for: which
pull requests it picks, and the refreshes it pushes to a scratch fork.
"""

from __future__ import annotations

import argparse
from dataclasses import replace

import pytest

from basstler.git.commands import IntegrationStrategy
from basstler.git.remote_branch import RemoteBranch
from basstler.github.branch_pull_request import BranchPullRequest
from basstler.github.remote import GitHubRemote
from basstler.github.repository import PullRequestReference
from basstler.maintenance.commands import PushCommand, RestackCommand
from basstler.maintenance.restack_steps import BranchOutcome, RestackOutcome
from basstler.maintenance.upstream_pull_request_synchronization import (
    UpstreamPullRequestSynchronizationAction,
    UpstreamPullRequestSynchronizationChange,
)
from basstler.maintenance.upstream_review_refreshes import (
    UpstreamReviewRefreshSelection,
)
from basstler.stack.model import PullRequest
from basstler.upstream_reviews.action.branch import ActionBranch, ActionInstallation

from basstler_testing.constants.stack import RemoteName, StackBranch
from basstler_testing.fork_checkout import ForkCheckout
from basstler_testing.github.pull_request_samples import StackPullRequestNumber
from basstler_testing.maintenance.fork import (
    FixtureFile,
    a_parent_and_child,
    a_stack,
    the_board,
)
from .recorded_fork import AlreadyResolvedPass

UPSTREAM_PULL_REQUEST = 513
"""
The upstream pull request the child's branch was contributed as.
"""

BRANCH_OR_TAG = "v9.9.9"
"""
The release the fork's Action is installed at.
"""

CHILD = BranchPullRequest(StackBranch.CHILD, StackPullRequestNumber.CHILD)
"""
The child's fork pull request, the one contributed upstream.
"""

# %% a board whose child is contributed


def a_board_with_the_child_contributed() -> list[PullRequest]:
    """:return: :func:`the_board`, the child's pull request carrying its upstream one."""
    parent, child = the_board()
    return [parent, replace(child, upstream_pull_request=UPSTREAM_PULL_REQUEST)]


def action_branch(fork_checkout: ForkCheckout) -> RemoteBranch[GitHubRemote]:
    """
    :return: The fork's Action branch, as the scratch checkout reaches it.
    """
    return RemoteBranch(
        GitHubRemote(fork_checkout.git, RemoteName.ORIGIN), ActionBranch.NAME
    )


def install_the_action(fork_checkout: ForkCheckout) -> None:
    """
    Install the fork's Action, mirror included, on the scratch fork.
    """
    ActionInstallation(BRANCH_OR_TAG).install(action_branch(fork_checkout))


def child_refresh_branch(fork_checkout: ForkCheckout) -> str:
    """
    :return: The branch a refresh of the child's fork pull request is pushed on.
    """
    fork = AlreadyResolvedPass.over(
        fork_checkout, the_board()
    ).configuration.fork_repository
    return ActionBranch.for_refresh(
        PullRequestReference(fork, CHILD.pull_request_number)
    )


def refresh_branches(fork_checkout: ForkCheckout) -> list[str]:
    """:return: Every refresh branch on the scratch fork."""
    listed = fork_checkout.run_git(
        "ls-remote", "--heads", RemoteName.ORIGIN, f"{ActionBranch.REFRESHES}/*"
    )
    return [line.split("refs/heads/")[1] for line in listed.splitlines()]


# %% choosing what to refresh


def test_only_a_pushed_branch_with_an_upstream_pull_request_is_picked(
    fork_checkout: ForkCheckout,
):
    a_parent_and_child(fork_checkout)
    selection = UpstreamReviewRefreshSelection(
        a_stack(fork_checkout, a_board_with_the_child_contributed())
    )

    picked = selection.pushed([StackBranch.PARENT, StackBranch.CHILD])

    assert picked == [CHILD]


@pytest.mark.parametrize(
    ("outcome", "picked"),
    [
        (RestackOutcome.PUSHED, [CHILD]),
        (RestackOutcome.UP_TO_DATE, []),
        (RestackOutcome.CONFLICT, []),
        (RestackOutcome.WITHHELD, []),
    ],
)
def test_a_restacked_branch_is_picked_only_once_pushed(
    fork_checkout: ForkCheckout, outcome: RestackOutcome, picked: list
):
    a_parent_and_child(fork_checkout)
    selection = UpstreamReviewRefreshSelection(
        a_stack(fork_checkout, a_board_with_the_child_contributed())
    )
    restacked = BranchOutcome(
        StackBranch.CHILD, StackBranch.PARENT, IntegrationStrategy.MERGE, outcome
    )

    assert selection.restacked([restacked]) == picked


@pytest.mark.parametrize(
    ("action", "picked"),
    [
        (UpstreamPullRequestSynchronizationAction.LABEL_ADDED, [CHILD]),
        (UpstreamPullRequestSynchronizationAction.LINK_WRITTEN, [CHILD]),
        (UpstreamPullRequestSynchronizationAction.LABEL_REMOVED, []),
        (UpstreamPullRequestSynchronizationAction.LINK_REMOVED, []),
    ],
)
def test_a_branch_is_picked_once_its_upstream_pull_request_is_found(
    action: UpstreamPullRequestSynchronizationAction, picked: list
):
    change = UpstreamPullRequestSynchronizationChange(
        CHILD.branch, CHILD.pull_request_number, action
    )

    assert UpstreamReviewRefreshSelection.contributed([change]) == picked


# %% pushing the refreshes


def test_the_pass_pushes_one_refresh_per_pull_request(fork_checkout: ForkCheckout):
    a_parent_and_child(fork_checkout)
    install_the_action(fork_checkout)
    maintenance = AlreadyResolvedPass.over(
        fork_checkout, a_board_with_the_child_contributed()
    )

    refreshed = maintenance.refresh_upstream_reviews([CHILD, CHILD])

    assert refreshed == (CHILD,)
    assert refresh_branches(fork_checkout) == [child_refresh_branch(fork_checkout)]


def test_a_fork_without_the_mirror_is_asked_for_no_refresh(
    fork_checkout: ForkCheckout,
):
    a_parent_and_child(fork_checkout)
    maintenance = AlreadyResolvedPass.over(
        fork_checkout, a_board_with_the_child_contributed()
    )

    assert maintenance.refresh_upstream_reviews([CHILD]) == ()
    assert refresh_branches(fork_checkout) == []


def test_a_project_without_an_upstream_is_asked_for_no_refresh(
    fork_checkout: ForkCheckout,
):
    a_parent_and_child(fork_checkout)
    install_the_action(fork_checkout)
    maintenance = AlreadyResolvedPass.over(
        fork_checkout, a_board_with_the_child_contributed()
    )
    without_upstream = replace(
        maintenance,
        configuration=replace(maintenance.configuration, upstream_repository=None),
    )

    assert without_upstream.refresh_upstream_reviews([CHILD]) == ()
    assert refresh_branches(fork_checkout) == []


def test_pushing_a_contributed_branch_refreshes_its_upstream_review(
    fork_checkout: ForkCheckout,
):
    a_parent_and_child(fork_checkout)
    install_the_action(fork_checkout)
    fork_checkout.run_git("checkout", "--quiet", StackBranch.CHILD)
    fork_checkout.commit(FixtureFile.ON_THE_BASE, "a fix\n")

    PushCommand().run(
        AlreadyResolvedPass.over(fork_checkout, a_board_with_the_child_contributed()),
        argparse.Namespace(),
    )

    assert refresh_branches(fork_checkout) == [child_refresh_branch(fork_checkout)]


def test_restacking_a_contributed_branch_refreshes_its_upstream_review(
    fork_checkout: ForkCheckout,
):
    a_parent_and_child(fork_checkout)
    install_the_action(fork_checkout)
    fork_checkout.commit_on(StackBranch.PARENT, FixtureFile.ON_THE_BASE, "moved\n")

    RestackCommand().run(
        AlreadyResolvedPass.over(fork_checkout, a_board_with_the_child_contributed()),
        argparse.Namespace(stacked_on=None),
    )

    assert refresh_branches(fork_checkout) == [child_refresh_branch(fork_checkout)]


def test_a_fork_whose_action_branch_cannot_be_fetched_is_asked_for_no_refresh(
    fork_checkout: ForkCheckout,
):
    """
    The refresh is a by-product of the pass, so a fetch that fails leaves the comment as
    it was rather than ending the pass.
    """
    a_parent_and_child(fork_checkout)
    install_the_action(fork_checkout)
    fork_checkout.lock_reference(action_branch(fork_checkout).local_reference)
    maintenance = AlreadyResolvedPass.over(
        fork_checkout, a_board_with_the_child_contributed()
    )

    assert maintenance.refresh_upstream_reviews([CHILD]) == ()
    assert refresh_branches(fork_checkout) == []
