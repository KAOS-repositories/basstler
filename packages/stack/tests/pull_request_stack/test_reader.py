"""
Tests for reading a stack from the bases of a repository's pull requests.
"""

from __future__ import annotations

import pytest
from krrood.adapters.json_serializer import to_json

from basstler.git.commit import GitCommit
from basstler.github.repository import PullRequestReference
from basstler.pull_request_stack.exceptions import (
    BranchWithoutOpenPullRequestError,
    CyclicBasesError,
)
from basstler.pull_request_stack.reader import PullRequestStackReader
from basstler_testing.constants.stack import StackBranch

from .listed_pull_requests import (
    OTHER_REPOSITORY,
    STACK_REPOSITORY,
    ListedPullRequests,
    stack_branch,
)

RELEASE_BRANCH = "release"
"""
A long-lived branch the default branch is merged into.
"""

# %% the branches and the parents read


def branches_and_parents(listed: ListedPullRequests, branch: str) -> list[tuple]:
    """
    :param listed: The repository's pull requests.
    :param branch: The branch the stack is read from.
    :return: Each pull request of the stack read as its branch and parent, in order.
    """
    stack = PullRequestStackReader(listed.client(), STACK_REPOSITORY).read_from_branch(
        stack_branch(branch)
    )
    return [
        (pull_request.head.name, pull_request.parent.name)
        for pull_request in stack.pull_requests
    ]


def test_a_chain_is_read_from_its_middle_down_to_its_root_and_up_to_its_top():
    """
    A stack named by any of its branches holds every branch below and above it.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)
    listed.open(StackBranch.ENGINE_DOCS, StackBranch.ENGINE_UI)

    assert branches_and_parents(listed, StackBranch.ENGINE_UI) == [
        (StackBranch.ENGINE, StackBranch.BASE),
        (StackBranch.ENGINE_UI, StackBranch.ENGINE),
        (StackBranch.ENGINE_DOCS, StackBranch.ENGINE_UI),
    ]


def test_the_root_is_the_base_the_bottom_pull_request_builds_on():
    """
    The root is a branch no open pull request is opened from.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)

    stack = PullRequestStackReader(listed.client(), STACK_REPOSITORY).read_from_branch(
        stack_branch(StackBranch.ENGINE_UI)
    )

    assert stack.root.name == StackBranch.BASE


def test_the_whole_tree_on_the_bottom_pull_request_is_one_stack():
    """
    A sibling of the named branch is in the stack, since restacking their parent moves
    it too.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)
    listed.open(StackBranch.ENGINE_DOCS, StackBranch.ENGINE)

    assert branches_and_parents(listed, StackBranch.ENGINE_DOCS) == [
        (StackBranch.ENGINE, StackBranch.BASE),
        (StackBranch.ENGINE_UI, StackBranch.ENGINE),
        (StackBranch.ENGINE_DOCS, StackBranch.ENGINE),
    ]


def test_another_pull_request_onto_the_root_is_another_stack():
    """
    Pull requests sharing only the root are separate stacks.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    listed.open(StackBranch.PARSER, StackBranch.BASE)

    assert branches_and_parents(listed, StackBranch.ENGINE) == [
        (StackBranch.ENGINE, StackBranch.BASE)
    ]


# %% bases that landed


def test_a_base_that_merged_into_the_root_leaves_its_child_building_on_the_root():
    """
    A squash-merged base's head is where its child's own work starts.
    """
    listed = ListedPullRequests()
    landed = listed.merged(StackBranch.ENGINE, StackBranch.BASE, head_commit="1" * 40)
    listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)

    stack = PullRequestStackReader(listed.client(), STACK_REPOSITORY).read_from_branch(
        stack_branch(StackBranch.ENGINE_UI)
    )

    assert (
        stack.root.name,
        stack.pull_requests[0].parent.name,
        stack.pull_requests[0].work_start,
    ) == (StackBranch.BASE, StackBranch.BASE, GitCommit(landed.head.commit))


def test_a_base_that_merged_into_an_open_branch_leaves_its_child_on_that_branch():
    """
    A child is found through a base that merged into the branch it is read from.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    landed = listed.merged(
        StackBranch.ENGINE_UI, StackBranch.ENGINE, head_commit="2" * 40
    )
    listed.open(StackBranch.ENGINE_DOCS, StackBranch.ENGINE_UI)

    stack = PullRequestStackReader(listed.client(), STACK_REPOSITORY).read_from_branch(
        stack_branch(StackBranch.ENGINE)
    )

    assert [
        (
            pull_request.head.name,
            pull_request.parent.name,
            pull_request.work_start,
        )
        for pull_request in stack.pull_requests
    ] == [
        (StackBranch.ENGINE, StackBranch.BASE, None),
        (StackBranch.ENGINE_DOCS, StackBranch.ENGINE, GitCommit(landed.head.commit)),
    ]


# %% what the stack leaves out


def test_a_pull_request_from_another_repository_is_listed_apart_and_not_followed():
    """
    The stack cannot push to another repository's branch, so it is not part of it.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    foreign = listed.open(
        StackBranch.ENGINE_UI, StackBranch.ENGINE, head_repository=OTHER_REPOSITORY
    )

    stack = PullRequestStackReader(listed.client(), STACK_REPOSITORY).read_from_branch(
        stack_branch(StackBranch.ENGINE)
    )

    assert (
        [pull_request.head.name for pull_request in stack.pull_requests],
        [pull_request.number for pull_request in stack.other_repository_pull_requests],
    ) == ([StackBranch.ENGINE], [foreign.number])


# %% how the stack is named


def test_a_stack_read_from_a_pull_request_is_the_stack_read_from_its_branch():
    """
    A pull request names the stack its head branch belongs to.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    child = listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)
    reader = PullRequestStackReader(listed.client(), STACK_REPOSITORY)

    assert to_json(
        reader.read_from_pull_request(
            PullRequestReference(STACK_REPOSITORY, child.number)
        )
    ) == to_json(reader.read_from_branch(stack_branch(StackBranch.ENGINE_UI)))


def test_a_branch_no_open_pull_request_is_opened_from_names_no_stack():
    """
    A branch outside every stack is refused rather than read as an empty stack.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)

    with pytest.raises(BranchWithoutOpenPullRequestError):
        PullRequestStackReader(
            listed.client(StackBranch.PARSER), STACK_REPOSITORY
        ).read_from_branch(stack_branch(StackBranch.PARSER))


def test_bases_leading_back_to_a_branch_are_refused():
    """
    Bases forming a cycle are refused rather than followed forever.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.ENGINE_UI)
    listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)

    with pytest.raises(CyclicBasesError):
        PullRequestStackReader(listed.client(), STACK_REPOSITORY).read_from_branch(
            stack_branch(StackBranch.ENGINE)
        )


def test_a_branch_that_lives_on_after_its_pull_request_merged_has_not_landed():
    """
    ``main`` merged into a release branch once is still the root of the stacks on it,
    not a base that landed in the release branch.
    """
    listed = ListedPullRequests()
    listed.merged(StackBranch.BASE, RELEASE_BRANCH, head_commit="1" * 40)
    listed.branch_tips[StackBranch.BASE] = "2" * 40
    listed.open(StackBranch.ENGINE, StackBranch.BASE)

    stack = PullRequestStackReader(listed.client(), STACK_REPOSITORY).read_from_branch(
        stack_branch(StackBranch.ENGINE)
    )

    assert (stack.root.name, stack.pull_requests[0].landed_bases) == (
        StackBranch.BASE,
        (),
    )


def test_a_kept_branch_still_at_its_merged_head_has_landed():
    """
    A branch not deleted after its pull request merged has landed while it has not moved
    since.
    """
    listed = ListedPullRequests()
    landed = listed.merged(StackBranch.ENGINE, StackBranch.BASE, head_commit="1" * 40)
    listed.branch_tips[StackBranch.ENGINE] = landed.head.commit
    listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)

    stack = PullRequestStackReader(listed.client(), STACK_REPOSITORY).read_from_branch(
        stack_branch(StackBranch.ENGINE_UI)
    )

    assert stack.pull_requests[0].landed_bases == (landed,)


def test_merged_pull_requests_onto_the_stack_from_a_living_branch_add_nothing():
    """
    ``main`` merged into a stack branch to update it does not bring the stacks on
    ``main`` into this one.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    listed.merged(StackBranch.BASE, StackBranch.ENGINE, head_commit="1" * 40)
    listed.branch_tips[StackBranch.BASE] = "2" * 40
    listed.open(StackBranch.PARSER, StackBranch.BASE)

    assert branches_and_parents(listed, StackBranch.ENGINE) == [
        (StackBranch.ENGINE, StackBranch.BASE)
    ]
