"""
Tests for changing the invoking checkout for a while: detaching it, and adding a scratch
worktree to it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.git.branch import Branch
from basstler.git.commands import GitCommandFailed
from basstler.git.local_repository import LocalRepository
from basstler.git.worktree import DetachedCheckout, ScratchWorktree
from basstler.text_file import TextFile

from basstler_testing.fork_checkout import UPSTREAM_BASE, ForkCheckout

# %% helpers


FIRST_FILE = "a-file"
"""
The file :meth:`ForkCheckout.create` commits first.
"""


class SwitchingBackFailed(RuntimeError):
    """
    Raised inside a detachment, standing for whatever failure a caller's work ends in.
    """


def move_branch_under_local_changes(checkout: ForkCheckout) -> None:
    """
    Move the checked-out branch to a commit changing :data:`FIRST_FILE`, and change that
    file in the working tree too, so switching back to the branch is refused.
    """
    moved = checkout.git.commit_files(
        checkout.git.commit_at(UPSTREAM_BASE), {FIRST_FILE: "the moved line"}, "move"
    )
    checkout.run_git("update-ref", f"{Branch.namespace}/{UPSTREAM_BASE}", moved)
    TextFile(checkout.project_root / FIRST_FILE).write("an uncommitted line\n")


def fail_while_detached(checkout: ForkCheckout) -> None:
    """
    Fail inside a detachment whose switch back fails too.

    :raises SwitchingBackFailed: Always.
    """
    with DetachedCheckout.detaching(checkout.git):
        move_branch_under_local_changes(checkout)
        raise SwitchingBackFailed()


# %% detaching the checkout


def test_a_detachment_names_the_branch_of_the_checkout(fork_checkout: ForkCheckout):
    """
    A checkout on a branch is detached from that branch of its own repository.
    """
    detachment = DetachedCheckout.detaching(fork_checkout.git)
    assert detachment.branch == Branch(
        LocalRepository(fork_checkout.git), UPSTREAM_BASE
    )


def test_a_detached_checkout_has_no_branch_to_return_to(fork_checkout: ForkCheckout):
    """
    A checkout already detached has no branch to put it back on.
    """
    fork_checkout.run_git("checkout", "--quiet", "--detach")
    assert DetachedCheckout.detaching(fork_checkout.git).branch is None


def test_a_detachment_puts_the_checkout_back_on_its_branch(fork_checkout: ForkCheckout):
    """
    The checkout is off its branch inside the detachment and on it again afterwards.
    """
    with DetachedCheckout.detaching(fork_checkout.git):
        inside = fork_checkout.git.checked_out_branch()
    assert (inside, fork_checkout.git.checked_out_branch()) == ("", UPSTREAM_BASE)


def test_switching_back_that_fails_is_raised(fork_checkout: ForkCheckout):
    """
    A checkout that cannot be put back on its branch is an error, not a checkout left
    detached without a word.
    """
    with pytest.raises(GitCommandFailed):
        with DetachedCheckout.detaching(fork_checkout.git):
            move_branch_under_local_changes(fork_checkout)


def test_switching_back_never_replaces_the_failure_on_its_way_out(
    fork_checkout: ForkCheckout,
):
    """
    While the work inside the detachment fails, a failing switch back leaves that
    failure to be raised.
    """
    with pytest.raises(SwitchingBackFailed):
        fail_while_detached(fork_checkout)


# %% the scratch worktree


def test_a_scratch_worktree_runs_git_outside_the_checkout(fork_checkout: ForkCheckout):
    """
    The worktree's runner works in a directory of its own, at the checkout's commit.
    """
    with ScratchWorktree.added_to(fork_checkout.git) as worktree:
        place = worktree.working_directory
        commit = worktree.commit_at("HEAD")
    assert (place != fork_checkout.project_root, commit) == (
        True,
        fork_checkout.git.commit_at(UPSTREAM_BASE),
    )


def test_a_scratch_worktree_is_removed_afterwards(fork_checkout: ForkCheckout):
    """
    Leaving the worktree removes its directory and its registration in the checkout.
    """
    with ScratchWorktree.added_to(fork_checkout.git) as worktree:
        place: Path = worktree.working_directory
    listed = fork_checkout.run_git("worktree", "list", "--porcelain")
    assert (place.exists(), str(place) in listed) == (False, False)
