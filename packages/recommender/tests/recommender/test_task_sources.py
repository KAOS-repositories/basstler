"""
Tests for basstler.recommender.task_source: which tasks each source draws from a
repository's plans and issues, and what it reports as waiting on someone else.
"""

from __future__ import annotations

import pytest

from basstler.github.account import GitHubAccount
from basstler.github.constants import MergeableState
from basstler.github.pull_request_state import (
    LiveState,
)
from basstler.github.states import CombinedCheckState
from basstler.plan.model import ItemStatus
from basstler.recommender.task_source import (
    IssueSource,
    PullRequestStageSource,
    StartableItemSource,
)
from basstler.recommender.work_task import (
    ChecksFailed,
    ConflictsWithBase,
    DraftToReview,
    IssueTask,
    PullRequestStageTask,
    ReadyToMerge,
    StartableItemTask,
    ThreadsUnresolved,
    WaitingReason,
    WaitingWork,
)

from basstler_testing.fixture_plans import experiment_plan_questions
from basstler_testing.manifest_builders import manifest_item

from .ranked_work_builders import (
    PULL_REQUEST_NUMBER,
    REPOSITORY,
    RecordedIssues,
    open_pull_request_on,
    repository_work,
    resolved_plan,
)

ONLY_MERGING_LEFT = {
    "check_state": CombinedCheckState.SUCCESS,
    "unresolved_review_thread_count": 0,
    "requested_reviewers": [],
    "merges_into_default_branch": True,
}
"""
The record fields of a pull request out of draft that only needs merging.
"""

# %% the stage an open pull request is at


def plan_with_an_open_pull_request(
    status: ItemStatus = ItemStatus.IN_PROGRESS, **record_fields
):
    """
    :param status: The status of the plan's one item.
    :param record_fields: The fields of its open pull request's record.
    :return: The plan, its item holding the pull request.
    """
    plan = resolved_plan(
        manifest_item("a", status=status.value, pull_request_number=PULL_REQUEST_NUMBER)
    )
    open_pull_request_on(plan.plan.items[0], **record_fields)
    return plan


@pytest.mark.parametrize(
    ("record_fields", "stage_class"),
    [
        ({"mergeable_state": MergeableState.DIRTY}, ConflictsWithBase),
        ({"check_state": CombinedCheckState.FAILURE}, ChecksFailed),
        ({"unresolved_review_thread_count": 2}, ThreadsUnresolved),
        ({"draft": True}, DraftToReview),
        ({"draft": True, "check_state": CombinedCheckState.FAILURE}, ChecksFailed),
        (ONLY_MERGING_LEFT, ReadyToMerge),
        (
            {**ONLY_MERGING_LEFT, "requested_reviewers": [GitHubAccount("a-reviewer")]},
            None,
        ),
        ({**ONLY_MERGING_LEFT, "requested_reviewers": None}, None),
        ({**ONLY_MERGING_LEFT, "unresolved_review_thread_count": None}, None),
        ({**ONLY_MERGING_LEFT, "check_state": CombinedCheckState.PENDING}, None),
        ({**ONLY_MERGING_LEFT, "merges_into_default_branch": False}, None),
        ({**ONLY_MERGING_LEFT, "merges_into_default_branch": None}, None),
        ({}, None),
    ],
)
def test_an_open_pull_request_is_at_the_first_stage_it_needs_its_owner_at(
    record_fields, stage_class
):
    """
    A draft with failed checks is at the checks first.

    A ready pull request is merged only once its checks passed, its threads were read as
    resolved, no reviewer is asked for and it merges into the default branch; otherwise
    it is at no stage.
    """
    plan = plan_with_an_open_pull_request(**record_fields)
    stage = PullRequestStageSource().stage_due_on(plan.plan.items[0])
    assert stage is stage_class


# %% startable items


def test_a_not_started_item_with_no_dependencies_is_startable():
    """
    The task names the plan and the item to start.
    """
    plan = resolved_plan(manifest_item("a"))
    assert StartableItemSource().tasks_in(repository_work(plan)) == [
        StartableItemTask(REPOSITORY, plan.plan, plan.plan.items[0])
    ]


@pytest.mark.parametrize(
    ("dependency_state", "startable"),
    [
        (LiveState.NO_PULL_REQUEST, False),
        (LiveState.OPEN_DRAFT, False),
        (LiveState.OPEN_READY, True),
        (LiveState.MERGED, True),
    ],
)
def test_an_item_is_startable_once_its_dependency_is_ready_to_build_on(
    dependency_state, startable
):
    """
    The dependency is in progress throughout; only its pull request's state differs.
    """
    plan = resolved_plan(
        manifest_item("a", status=ItemStatus.IN_PROGRESS.value),
        manifest_item("b", depends_on=["a"]),
    )
    plan.plan.items[0].live_state = dependency_state
    tasks = StartableItemSource().tasks_in(repository_work(plan))
    assert [task.item.identifier for task in tasks] == (["b"] if startable else [])


@pytest.mark.parametrize(
    "status",
    [status for status in ItemStatus if status is not ItemStatus.NOT_STARTED],
)
def test_an_item_past_not_started_is_not_startable(status):
    """
    Only a not-started item is started.
    """
    plan = resolved_plan(manifest_item("a", status=status.value))
    assert StartableItemSource().tasks_in(repository_work(plan)) == []


def test_a_not_started_item_with_an_open_pull_request_is_not_startable():
    """
    Its pull request is moved on instead.
    """
    plan = resolved_plan(manifest_item("a", pull_request_number=PULL_REQUEST_NUMBER))
    open_pull_request_on(plan.plan.items[0], draft=True)
    assert StartableItemSource().tasks_in(repository_work(plan)) == []


# %% pull request stages


def stage_source() -> PullRequestStageSource:
    """
    :return: The source with the stages it has by default.
    """
    return PullRequestStageSource()


def test_an_open_pull_request_at_a_stage_is_a_task_for_that_stage():
    """
    A draft is at its author's own review.
    """
    plan = plan_with_an_open_pull_request(draft=True)
    assert stage_source().tasks_in(repository_work(plan)) == [
        PullRequestStageTask(REPOSITORY, plan.plan, plan.plan.items[0], DraftToReview)
    ]


def test_an_open_pull_request_at_a_stage_does_not_wait():
    """
    What the owner has to act on is not shown as waiting too.
    """
    plan = plan_with_an_open_pull_request(draft=True)
    assert stage_source().waiting_work_in(repository_work(plan)) == []


@pytest.mark.parametrize(
    ("check_state", "reason"),
    [
        (CombinedCheckState.PENDING, WaitingReason.CHECKS_RUNNING),
        (CombinedCheckState.EXPECTED, WaitingReason.CHECKS_RUNNING),
        (CombinedCheckState.SUCCESS, WaitingReason.REVIEW),
        (CombinedCheckState.NOT_REPORTED, WaitingReason.REVIEW),
        (None, WaitingReason.REVIEW),
    ],
)
def test_a_ready_pull_request_with_nothing_to_fix_waits(check_state, reason):
    """
    Its reviewers were not read, so it is not known to need only merging: it waits on
    its checks while they run, on a review otherwise, and is no task.
    """
    plan = plan_with_an_open_pull_request(check_state=check_state)
    item = plan.plan.items[0]
    work = repository_work(plan)
    assert stage_source().tasks_in(work) == []
    assert stage_source().waiting_work_in(work) == [
        WaitingWork(REPOSITORY, item.title, item.pull_request_reference.url, reason)
    ]


def test_a_stacked_pull_request_with_only_merging_left_waits_for_its_base():
    """
    Merging it would land it on the pull request it is stacked on, not on the default
    branch, so it waits for that one to merge.
    """
    plan = plan_with_an_open_pull_request(
        **{**ONLY_MERGING_LEFT, "merges_into_default_branch": False}
    )
    item = plan.plan.items[0]
    work = repository_work(plan)
    assert stage_source().tasks_in(work) == []
    assert stage_source().waiting_work_in(work) == [
        WaitingWork(
            REPOSITORY,
            item.title,
            item.pull_request_reference.url,
            WaitingReason.STACKED,
        )
    ]


def test_a_stacked_pull_request_asking_for_review_waits_for_the_review():
    """
    A review someone else is asked for is what it waits on first.
    """
    plan = plan_with_an_open_pull_request(
        **{
            **ONLY_MERGING_LEFT,
            "merges_into_default_branch": False,
            "requested_reviewers": [GitHubAccount("a-reviewer")],
        }
    )
    [waiting] = stage_source().waiting_work_in(repository_work(plan))
    assert waiting.reason is WaitingReason.REVIEW


def test_an_experiments_pull_request_is_no_task_and_waits_for_its_verdict():
    """
    An experiment is never merged, so it needs nothing of its owner however far its pull
    request is.
    """
    plan = resolved_plan(
        manifest_item(
            "a",
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=PULL_REQUEST_NUMBER,
            experiment=experiment_plan_questions(),
        )
    )
    item = plan.plan.items[0]
    open_pull_request_on(item, **ONLY_MERGING_LEFT)
    work = repository_work(plan)
    assert stage_source().tasks_in(work) == []
    assert stage_source().waiting_work_in(work) == [
        WaitingWork(
            REPOSITORY,
            item.title,
            item.pull_request_reference.url,
            WaitingReason.EXPERIMENT,
        )
    ]


def test_a_deferred_items_open_pull_request_is_neither_a_task_nor_waiting():
    """
    An item set aside is not pursued, whatever its pull request needs.
    """
    plan = plan_with_an_open_pull_request(ItemStatus.DEFERRED, draft=True)
    work = repository_work(plan)
    assert stage_source().tasks_in(work) == []
    assert stage_source().waiting_work_in(work) == []


# %% open issues


def issue_work():
    """
    :return: The recorded issues, and the work of a repository holding all of them
        whose one plan is tracked in the owner's own issue.
    """
    issues = RecordedIssues.read()
    plan = resolved_plan(tracking_issue=issues.opened_by_owner.number)
    return issues, repository_work(
        plan,
        issues=(
            issues.unassigned,
            issues.assigned_to_another,
            issues.opened_by_owner,
            issues.assigned_to_owner,
        ),
    )


def test_an_issue_nobody_else_is_assigned_to_is_a_task():
    """
    The unassigned issue and the one assigned to the owner are tasks; the one a plan is
    tracked in and the one assigned to someone else are not.
    """
    issues, work = issue_work()
    assert IssueSource().tasks_in(work) == [
        IssueTask(REPOSITORY, issues.unassigned),
        IssueTask(REPOSITORY, issues.assigned_to_owner),
    ]


def test_the_owners_own_issue_no_plan_is_tracked_in_is_a_task():
    """
    The repository has no plan, so the owner's own issue tracks none.
    """
    own = RecordedIssues.read().opened_by_owner
    assert IssueSource().tasks_in(repository_work(issues=(own,))) == [
        IssueTask(REPOSITORY, own)
    ]


def test_an_issue_assigned_to_someone_else_waits():
    """
    Only the issue assigned to another account is shown as waiting.
    """
    issues, work = issue_work()
    assigned = issues.assigned_to_another
    assert IssueSource().waiting_work_in(work) == [
        WaitingWork(REPOSITORY, assigned.title, assigned.url, WaitingReason.ASSIGNEE)
    ]
