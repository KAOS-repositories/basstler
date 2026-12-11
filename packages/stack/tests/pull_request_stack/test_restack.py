"""
Tests for restacking a stack with ``git rebase --update-refs`` and publishing it under
leases, against bare repositories standing in for the fork.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath

from basstler.git.branch import Branch
from basstler.git.remote import Remote
from basstler.github.pull_request import PullRequestBase
from basstler.pull_request_stack.reader import PullRequestStackReader
from basstler.pull_request_stack.restack import (
    BranchRestackOutcome,
    RestackReport,
    StackRestack,
)
from basstler.text_file import TextFile

from basstler_testing.constants.environment import FileMode
from basstler_testing.constants.stack import RemoteName, StackBranch
from basstler_testing.fork_checkout import ForkCheckout
from basstler_testing.github.recorded_client import RecordedGitHubClient

from .listed_pull_requests import STACK_REPOSITORY, ListedPullRequests, stack_branch

# %% building and restacking a stack


class GitDirectory(StrEnum):
    """
    The directories of a bare repository a test writes into.
    """

    HOOKS = "hooks"
    """
    Where the repository's hooks live.
    """


class ServerHook(StrEnum):
    """
    The hooks a repository runs when it is pushed to, named as git looks them up.
    """

    PRE_RECEIVE = "pre-receive"
    """
    Runs before any reference is updated, refusing the whole push when it fails.
    """


SHARED_FILE = "a-shared-file"
"""
A file both the root and a branch of the stack change, so they conflict.
"""

REJECTING_HOOK = "#!/bin/sh\necho 'the fork refuses every push' >&2\nexit 1\n"
"""
A ``pre-receive`` hook making the fork refuse every push.
"""


@dataclass
class RestackRun:
    """
    One restack of a stack read from :class:`ListedPullRequests`, and what it wrote to
    GitHub.
    """

    report: RestackReport
    """
    What became of each branch.
    """

    client: RecordedGitHubClient
    """
    The client the stack was read and its pull requests retargeted through.
    """

    @property
    def outcomes(self) -> dict[str, BranchRestackOutcome]:
        """
        :return: Each branch's outcome, by branch.
        """
        return {
            branch.pull_request.role_taker.head.name: branch.outcome
            for branch in self.report.branches
        }


def restack(
    fork_checkout: ForkCheckout, listed: ListedPullRequests, branch: str
) -> RestackRun:
    """
    :param fork_checkout: The checkout to restack from.
    :param listed: The fork's pull requests.
    :param branch: The branch the stack is named by.
    :return: The restack of that stack.
    """
    client = listed.client()
    stack = PullRequestStackReader(client, STACK_REPOSITORY).read_from_branch(
        stack_branch(branch)
    )
    report = StackRestack(
        stack, Remote(fork_checkout.git, RemoteName.ORIGIN), client
    ).run()
    return RestackRun(report, client)


def a_chain(fork_checkout: ForkCheckout) -> ListedPullRequests:
    """
    Publish ``engine``, ``engine-ui`` on it and ``engine-docs`` on that, each with a
    pull request onto the one below.

    :param fork_checkout: The checkout to build them in.
    :return: Their pull requests.
    """
    listed = ListedPullRequests()
    below = StackBranch.BASE
    for branch in (StackBranch.ENGINE, StackBranch.ENGINE_UI, StackBranch.ENGINE_DOCS):
        fork_checkout.branch_from(branch, f"{RemoteName.ORIGIN}/{below}")
        listed.open(branch, below)
        below = branch
    return listed


def holds(fork_checkout: ForkCheckout, ancestor: str, branch: str) -> bool:
    """
    :return: Whether the fork's *branch* holds the fork's *ancestor*.
    """
    fork_checkout.run_git("fetch", "--quiet", RemoteName.ORIGIN)
    return fork_checkout.git.contains(
        f"{RemoteName.ORIGIN}/{ancestor}", f"{RemoteName.ORIGIN}/{branch}"
    )


# %% carrying a move up the stack


def test_a_moved_branch_is_carried_into_every_branch_above_it(
    fork_checkout: ForkCheckout,
):
    """
    Every branch above a moved branch is rebased, the one below left as it is.
    """
    listed = a_chain(fork_checkout)
    fork_checkout.commit_on(StackBranch.ENGINE, "a-later-file", "the engine moved\n")

    run = restack(fork_checkout, listed, StackBranch.ENGINE_UI)

    assert (
        run.outcomes,
        holds(fork_checkout, StackBranch.ENGINE, StackBranch.ENGINE_UI),
        holds(fork_checkout, StackBranch.ENGINE_UI, StackBranch.ENGINE_DOCS),
    ) == (
        {
            StackBranch.ENGINE: BranchRestackOutcome.ALREADY_CURRENT,
            StackBranch.ENGINE_UI: BranchRestackOutcome.RESTACKED,
            StackBranch.ENGINE_DOCS: BranchRestackOutcome.RESTACKED,
        },
        True,
        True,
    )


def test_a_moved_root_is_carried_into_every_branch_of_a_tree(
    fork_checkout: ForkCheckout,
):
    """
    Both children of one parent are rebased onto its rebased commit.
    """
    listed = ListedPullRequests()
    fork_checkout.branch_from(
        StackBranch.ENGINE, f"{RemoteName.ORIGIN}/{StackBranch.BASE}"
    )
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    for branch in (StackBranch.ENGINE_UI, StackBranch.ENGINE_DOCS):
        fork_checkout.branch_from(branch, f"{RemoteName.ORIGIN}/{StackBranch.ENGINE}")
        listed.open(branch, StackBranch.ENGINE)
    fork_checkout.commit_on(StackBranch.BASE, "a-later-file", "the root moved\n")

    run = restack(fork_checkout, listed, StackBranch.ENGINE)

    assert (
        set(run.outcomes.values()),
        holds(fork_checkout, StackBranch.BASE, StackBranch.ENGINE_UI),
        holds(fork_checkout, StackBranch.ENGINE, StackBranch.ENGINE_UI),
        holds(fork_checkout, StackBranch.ENGINE, StackBranch.ENGINE_DOCS),
    ) == ({BranchRestackOutcome.RESTACKED}, True, True, True)


# %% conflicts


def test_a_conflict_is_reported_on_the_branch_whose_commit_conflicts(
    fork_checkout: ForkCheckout,
):
    """
    The conflict is not resolved: the branches at and above it stay as published.
    """
    listed = a_chain(fork_checkout)
    fork_checkout.commit_on(StackBranch.ENGINE_UI, SHARED_FILE, "the branch's line\n")
    fork_checkout.commit_on(StackBranch.BASE, SHARED_FILE, "the root's line\n")
    published_above = {
        branch: fork_checkout.commit_on_the_fork(branch)
        for branch in (StackBranch.ENGINE_UI, StackBranch.ENGINE_DOCS)
    }

    run = restack(fork_checkout, listed, StackBranch.ENGINE_DOCS)

    conflict = next(
        branch
        for branch in run.report.branches
        if branch.pull_request.role_taker.head.name == StackBranch.ENGINE_UI
    )
    assert (
        run.outcomes,
        conflict.conflicting_paths,
        {
            branch: fork_checkout.commit_on_the_fork(branch)
            for branch in published_above
        },
        holds(fork_checkout, StackBranch.BASE, StackBranch.ENGINE),
    ) == (
        {
            StackBranch.ENGINE: BranchRestackOutcome.RESTACKED,
            StackBranch.ENGINE_UI: BranchRestackOutcome.CONFLICTS,
            StackBranch.ENGINE_DOCS: BranchRestackOutcome.BLOCKED_BY_BRANCH_BELOW,
        },
        (PurePosixPath(SHARED_FILE),),
        published_above,
        True,
    )


def test_a_branch_above_a_conflict_names_the_branch_that_conflicts(
    fork_checkout: ForkCheckout,
):
    """
    A blocked branch names the conflict it waits on, however far below.
    """
    listed = a_chain(fork_checkout)
    fork_checkout.commit_on(StackBranch.ENGINE, SHARED_FILE, "the branch's line\n")
    fork_checkout.commit_on(StackBranch.BASE, SHARED_FILE, "the root's line\n")

    run = restack(fork_checkout, listed, StackBranch.ENGINE)

    assert [branch.blocking_branch for branch in run.report.branches] == [
        None,
        stack_branch(StackBranch.ENGINE),
        stack_branch(StackBranch.ENGINE),
    ]


# %% bases that landed


def test_a_squash_merged_base_leaves_its_child_on_the_root_with_its_own_work_alone(
    fork_checkout: ForkCheckout,
):
    """
    Only the child's own commits are replayed, and its pull request is retargeted.
    """
    listed = ListedPullRequests()
    fork_checkout.branch_from(
        StackBranch.ENGINE, f"{RemoteName.ORIGIN}/{StackBranch.BASE}"
    )
    engine_tip = fork_checkout.commit_on(
        StackBranch.ENGINE, fork_checkout.own_file(StackBranch.ENGINE), "revised\n"
    )
    fork_checkout.branch_from(
        StackBranch.ENGINE_UI, f"{RemoteName.ORIGIN}/{StackBranch.ENGINE}"
    )
    landed = listed.merged(StackBranch.ENGINE, StackBranch.BASE, engine_tip)
    child = listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)
    fork_checkout.run_git(
        "push",
        "--quiet",
        RemoteName.ORIGIN,
        f"{engine_tip}:refs/pull/{landed.number}/head",
    )
    fork_checkout.commit_on(
        StackBranch.BASE, fork_checkout.own_file(StackBranch.ENGINE), "revised\n"
    )

    run = restack(fork_checkout, listed, StackBranch.ENGINE_UI)

    assert (
        run.outcomes,
        fork_checkout.run_git(
            "diff",
            "--name-only",
            f"{RemoteName.ORIGIN}/{StackBranch.BASE}",
            f"{RemoteName.ORIGIN}/{StackBranch.ENGINE_UI}",
        ),
        run.client.writes,
    ) == (
        {StackBranch.ENGINE_UI: BranchRestackOutcome.RESTACKED},
        fork_checkout.own_file(StackBranch.ENGINE_UI),
        [
            PullRequestBase(
                repository=STACK_REPOSITORY,
                number=child.number,
                base=Branch(STACK_REPOSITORY, StackBranch.BASE),
            )
        ],
    )


# %% what is never overwritten


def test_unpublished_local_commits_hold_their_branch_and_those_above_it_back(
    fork_checkout: ForkCheckout,
):
    """
    A local copy ahead of the fork is never overwritten.
    """
    listed = a_chain(fork_checkout)
    fork_checkout.run_git("checkout", "--quiet", StackBranch.ENGINE)
    unpublished = fork_checkout.commit("an-unpublished-file", "not on the fork\n")
    fork_checkout.commit_on(StackBranch.BASE, "a-later-file", "the root moved\n")
    published = {
        branch: fork_checkout.commit_on_the_fork(branch)
        for branch in (StackBranch.ENGINE, StackBranch.ENGINE_UI)
    }

    run = restack(fork_checkout, listed, StackBranch.ENGINE)

    assert (
        run.outcomes,
        {branch: fork_checkout.commit_on_the_fork(branch) for branch in published},
        fork_checkout.git.local_commit(StackBranch.ENGINE),
    ) == (
        {
            StackBranch.ENGINE: BranchRestackOutcome.LOCAL_COMMITS_UNPUBLISHED,
            StackBranch.ENGINE_UI: BranchRestackOutcome.BLOCKED_BY_BRANCH_BELOW,
            StackBranch.ENGINE_DOCS: BranchRestackOutcome.BLOCKED_BY_BRANCH_BELOW,
        },
        published,
        unpublished,
    )


def test_a_refused_push_publishes_nothing_and_leaves_the_local_branches_alone(
    fork_checkout: ForkCheckout,
):
    """
    The push is atomic, so the fork never holds half a restack.
    """
    listed = a_chain(fork_checkout)
    fork_checkout.commit_on(StackBranch.ENGINE, "a-later-file", "the engine moved\n")
    local = {
        branch: fork_checkout.git.local_commit(branch)
        for branch in (StackBranch.ENGINE_UI, StackBranch.ENGINE_DOCS)
    }
    hook = fork_checkout.fork_path / GitDirectory.HOOKS / ServerHook.PRE_RECEIVE
    TextFile(hook).write(REJECTING_HOOK)
    hook.chmod(FileMode.EXECUTABLE)

    run = restack(fork_checkout, listed, StackBranch.ENGINE)

    assert (
        run.outcomes,
        {branch: fork_checkout.commit_on_the_fork(branch) for branch in local},
        {branch: fork_checkout.git.local_commit(branch) for branch in local},
    ) == (
        {
            StackBranch.ENGINE: BranchRestackOutcome.ALREADY_CURRENT,
            StackBranch.ENGINE_UI: BranchRestackOutcome.PUSH_REFUSED,
            StackBranch.ENGINE_DOCS: BranchRestackOutcome.PUSH_REFUSED,
        },
        local,
        local,
    )


# %% the invoking checkout


def test_the_invoking_checkout_stays_on_its_branch_at_the_restacked_commit(
    fork_checkout: ForkCheckout,
):
    """
    The caller picks up the restack of their own branch.
    """
    listed = a_chain(fork_checkout)
    fork_checkout.commit_on(StackBranch.ENGINE, "a-later-file", "the engine moved\n")
    fork_checkout.run_git("checkout", "--quiet", StackBranch.ENGINE_UI)

    restack(fork_checkout, listed, StackBranch.ENGINE_UI)

    assert (
        fork_checkout.git.checked_out_branch(),
        fork_checkout.git.commit_at("HEAD"),
    ) == (
        StackBranch.ENGINE_UI,
        fork_checkout.commit_on_the_fork(StackBranch.ENGINE_UI),
    )
