"""
Tests for basstler.recommender.task_source: which tasks each source draws from a
repository's plans and issues, and what it reports as waiting on someone else.
"""

from __future__ import annotations

import pytest

from basstler.github.constants import MergeableState
from basstler.github.pull_request_state import (
    LiveState,
    PullRequestRecord,
    PullRequestState,
)
from basstler.github.states import CombinedCheckState
from basstler.plan.model import ItemStatus
from basstler.recommender.task_source import (
    ExternalIssueSource,
    PullRequestStageSource,
    StartableItemSource,
)
from basstler.recommender.work_task import (
    ExternalIssueTask,
    PullRequestStage,
    PullRequestStageTask,
    StartableItemTask,
    WaitingReason,
    WaitingWork,
)

from basstler_testing.constants.stack import StackLabel
from basstler_testing.manifest_builders import manifest_item

from .ranked_work_builders import (
    PULL_REQUEST_NUMBER,
    REPOSITORY,
    issues_opened_by_others,
    open_pull_request_on,
    repository_work,
    resolved_plan,
)

# %% the stage an open pull request is at


@pytest.mark.parametrize(
    ("record_fields", "stage"),
    [
        (
            {"mergeable_state": MergeableState.DIRTY},
            PullRequestStage.CONFLICTS_WITH_BASE,
        ),
        ({"check_state": CombinedCheckState.FAILURE}, PullRequestStage.CHECKS_FAILED),
        ({"unresolved_review_thread_count": 2}, PullRequestStage.THREADS_UNRESOLVED),
        ({"draft": True}, PullRequestStage.DRAFT),
        (
            {"draft": True, "check_state": CombinedCheckState.FAILURE},
            PullRequestStage.CHECKS_FAILED,
        ),
        ({"check_state": CombinedCheckState.SUCCESS}, None),
        ({"unresolved_review_thread_count": 0}, None),
        ({}, None),
    ],
)
def test_an_open_pull_request_is_at_the_first_stage_it_needs_its_owner_at(
    record_fields, stage
):
    """
    A draft with failed checks is at the checks first; a ready pull request with nothing
    to fix is at no stage.
    """
    record = PullRequestRecord(state=PullRequestState.OPEN, **record_fields)
    assert PullRequestStage.due_on(record, StackLabel.NEEDS_RESOLUTION.value) is stage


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
    :return: The source, reading conflicts from the label the stack tests use.
    """
    return PullRequestStageSource(StackLabel.NEEDS_RESOLUTION.value)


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


def test_an_open_pull_request_at_a_stage_is_a_task_for_that_stage():
    """
    A draft is at its author's own review.
    """
    plan = plan_with_an_open_pull_request(draft=True)
    assert stage_source().tasks_in(repository_work(plan)) == [
        PullRequestStageTask(
            REPOSITORY, plan.plan, plan.plan.items[0], PullRequestStage.DRAFT
        )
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
        (None, WaitingReason.REVIEW),
    ],
)
def test_a_ready_pull_request_with_nothing_to_fix_waits(check_state, reason):
    """
    It waits on its checks while they run, on a review otherwise, and is no task.
    """
    plan = plan_with_an_open_pull_request(check_state=check_state)
    item = plan.plan.items[0]
    work = repository_work(plan)
    assert stage_source().tasks_in(work) == []
    assert stage_source().waiting_work_in(work) == [
        WaitingWork(REPOSITORY, item.title, item.pull_request_reference.url, reason)
    ]


def test_a_deferred_items_open_pull_request_is_neither_a_task_nor_waiting():
    """
    An item set aside is not pursued, whatever its pull request needs.
    """
    plan = plan_with_an_open_pull_request(ItemStatus.DEFERRED, draft=True)
    work = repository_work(plan)
    assert stage_source().tasks_in(work) == []
    assert stage_source().waiting_work_in(work) == []


# %% issues others opened


def test_an_issue_nobody_is_assigned_to_is_a_task():
    """
    Of the two issues others opened, only the first is assigned to nobody.
    """
    unassigned, assigned = issues_opened_by_others()
    work = repository_work(issues=(unassigned, assigned))
    assert ExternalIssueSource().tasks_in(work) == [
        ExternalIssueTask(REPOSITORY, unassigned)
    ]


def test_an_assigned_issue_waits():
    """
    The assigned issue is shown with what it waits on.
    """
    unassigned, assigned = issues_opened_by_others()
    work = repository_work(issues=(unassigned, assigned))
    assert ExternalIssueSource().waiting_work_in(work) == [
        WaitingWork(REPOSITORY, assigned.title, assigned.url, WaitingReason.ASSIGNEE)
    ]
