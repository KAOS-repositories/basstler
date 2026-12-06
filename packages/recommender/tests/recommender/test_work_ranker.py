"""
Tests for basstler.recommender.work_ranker: the order the policy ranks tasks in, what a
ranked task says of itself, and how the day's queue is filled.
"""

from __future__ import annotations

from basstler.plan.exceptions import UnknownManifestValue
from basstler.plan.model import ItemStatus, ManifestKey
from basstler.plan.work_classification import ItemKind
from basstler.recommender.task_source import PullRequestStageSource, StartableItemSource
from basstler.recommender.work_ranker import RankedTask, WorkRanker
from basstler.recommender.work_task import (
    ExternalIssueTask,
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
    ranking_policy,
    repository_work,
    resolved_plan,
)


def ranker() -> WorkRanker:
    """
    :return: A ranker by the dataset's ranking policy, reading conflicts from the label
        the stack tests use.
    """
    return WorkRanker(
        ranking_policy(),
        (
            PullRequestStageSource(StackLabel.NEEDS_RESOLUTION.value),
            StartableItemSource(),
        ),
    )


def ranked_identifiers(*items, issues=()) -> list[str]:
    """
    :param items: The items of one plan, as a manifest writes them; one naming a pull
        request has it open as a draft.
    :param issues: The issues others opened on the repository.
    :return: The ranked tasks' item ids, first ranked first.
    """
    plan = resolved_plan(*items)
    for item in plan.plan.items:
        if item.pull_request_number is not None:
            open_pull_request_on(item, draft=True)
    ranked = ranker().rank([repository_work(plan, issues=issues)])
    return [entry.task.item.identifier for entry in ranked.tasks]


# %% the order


def test_tasks_rank_by_the_policys_kind_order_first():
    """
    The policy ranks a bug before maintenance before a feature, whatever the plan's
    order.
    """
    assert ranked_identifiers(
        manifest_item("feature", kind=ItemKind.FEATURE.value),
        manifest_item("maintenance", kind=ItemKind.MAINTENANCE.value),
        manifest_item("bug", kind=ItemKind.BUG.value),
    ) == ["bug", "maintenance", "feature"]


def test_a_task_of_no_kind_ranks_after_every_kind():
    """
    An item saved before kinds existed names none.
    """
    assert ranked_identifiers(
        manifest_item("kindless", kind=None),
        manifest_item("feature", kind=ItemKind.FEATURE.value),
    ) == ["feature", "kindless"]


def test_moving_an_open_pull_request_on_ranks_before_starting_an_item_of_its_kind():
    """
    Both are features; the second has an open draft pull request.
    """
    assert ranked_identifiers(
        manifest_item("new"),
        manifest_item(
            "open",
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=PULL_REQUEST_NUMBER,
        ),
    ) == ["open", "new"]


def test_the_kind_order_outranks_an_open_pull_request():
    """
    Starting a bug ranks before moving a feature's pull request on.
    """
    assert ranked_identifiers(
        manifest_item(
            "open-feature",
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=PULL_REQUEST_NUMBER,
        ),
        manifest_item("new-bug", kind=ItemKind.BUG.value),
    ) == ["new-bug", "open-feature"]


def test_the_task_more_committed_items_wait_on_ranks_first():
    """
    A deferred item waits on ``few``, which does not count; a not-started one on
    ``many``.
    """
    assert ranked_identifiers(
        manifest_item("few"),
        manifest_item("many"),
        manifest_item(
            "set-aside", depends_on=["few"], status=ItemStatus.DEFERRED.value
        ),
        manifest_item("waiting", depends_on=["many"]),
    ) == ["many", "few"]


def test_the_smaller_task_ranks_first_and_one_not_sized_last():
    """
    The items differ only in the size bucket their estimate names.
    """
    assert ranked_identifiers(
        manifest_item("unsized"),
        manifest_item("large", size="L"),
        manifest_item("small", size="S"),
    ) == ["small", "large", "unsized"]


def test_leverage_outranks_size():
    """
    The large item has an item waiting on it, the small one none.
    """
    assert ranked_identifiers(
        manifest_item("small", size="S"),
        manifest_item("large", size="L"),
        manifest_item("waiting", depends_on=["large"]),
    ) == ["large", "small"]


def test_equally_ranked_tasks_keep_their_plans_order():
    """
    Nothing tells the two items apart.
    """
    assert ranked_identifiers(manifest_item("first"), manifest_item("second")) == [
        "first",
        "second",
    ]


# %% a ranked task


def test_an_open_pull_request_is_sized_by_the_lines_it_changes():
    """
    A change of 120 lines falls in the policy's medium bucket, whatever the item's own
    estimate says.
    """
    policy = ranking_policy()
    plan = resolved_plan(
        manifest_item("a", pull_request_number=PULL_REQUEST_NUMBER, size="S")
    )
    open_pull_request_on(plan.plan.items[0], draft=True, changed_line_count=120)
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks[0].size_bucket == policy.size_bucket_named("M")


def test_an_open_pull_request_whose_lines_are_unread_is_sized_by_the_items_estimate():
    """
    The record carries no changed line count.
    """
    policy = ranking_policy()
    plan = resolved_plan(
        manifest_item("a", pull_request_number=PULL_REQUEST_NUMBER, size="S")
    )
    open_pull_request_on(plan.plan.items[0], draft=True)
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks[0].size_bucket == policy.size_bucket_named("S")


def test_an_item_without_an_estimate_is_not_sized_and_counts_no_points():
    """
    Nothing sizes a not-started item but its own estimate.
    """
    ranked = ranker().rank([repository_work(resolved_plan(manifest_item("a")))])
    assert ranked.tasks[0].size_bucket is None
    assert ranked.tasks[0].points == 0


def test_an_estimate_naming_no_bucket_of_the_policy_is_a_finding():
    """
    The policy has no ``XXL`` bucket, so the item is not sized.
    """
    plan = resolved_plan(manifest_item("a", size="XXL"))
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks[0].size_bucket is None
    assert ranked.tasks[0].findings == (
        UnknownManifestValue(ManifestKey.SIZE, "XXL", "a"),
    )


def test_a_focus_the_policy_does_not_declare_is_a_finding():
    """
    The item inherits its plan's two areas, of which the policy declares the first.
    """
    declared = ranking_policy().focus_area_names[0]
    plan = resolved_plan(manifest_item("a"), focus=[declared, "undeclared"])
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks[0].findings == (
        UnknownManifestValue(ManifestKey.FOCUS, "undeclared", "a"),
    )


def test_a_ranked_task_gives_its_reasons_in_the_order_they_are_compared():
    """
    Its kind, why it is actionable, what waits on it and its size.
    """
    plan = resolved_plan(
        manifest_item("a", size="M"), manifest_item("b", depends_on=["a"])
    )
    first = ranker().rank([repository_work(plan)]).tasks[0]
    assert first.reasons == (
        first.task.kind.value,
        first.task.actionable_because,
        "committed items waiting on it: 1",
        first.size_label,
    )


def test_a_task_nothing_waits_on_gives_no_leverage_reason():
    """
    The reasons name only what ranked the task.
    """
    first = ranker().rank([repository_work(resolved_plan(manifest_item("a")))]).tasks[0]
    assert first.reasons == (
        first.task.kind.value,
        first.task.actionable_because,
        first.size_label,
    )


# %% issues others opened


def test_an_issue_nobody_is_assigned_to_ranks_as_a_bug():
    """
    It ranks before starting a feature and after a bug with an open pull request.
    """
    unassigned, _ = issues_opened_by_others()
    plan = resolved_plan(
        manifest_item("feature"),
        manifest_item(
            "open-bug",
            kind=ItemKind.BUG.value,
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=PULL_REQUEST_NUMBER,
        ),
    )
    open_pull_request_on(plan.plan.items[1], draft=True)
    ranked = WorkRanker(ranking_policy()).rank(
        [repository_work(plan, issues=(unassigned,))]
    )
    assert [entry.task.title for entry in ranked.tasks] == [
        plan.plan.items[1].title,
        unassigned.title,
        plan.plan.items[0].title,
    ]


# %% waiting work


def test_waiting_work_is_listed_and_never_ranked():
    """
    The assigned issue waits; the unassigned one is the only task.
    """
    unassigned, assigned = issues_opened_by_others()
    ranked = WorkRanker(ranking_policy()).rank(
        [repository_work(issues=(unassigned, assigned))]
    )
    assert [entry.task for entry in ranked.tasks] == [
        ExternalIssueTask(REPOSITORY, unassigned)
    ]
    assert ranked.waiting == (
        WaitingWork(REPOSITORY, assigned.title, assigned.url, WaitingReason.ASSIGNEE),
    )


# %% the day's queue


def test_the_days_queue_takes_as_many_tasks_of_a_source_as_it_has_slots():
    """
    The policy gives the startable items one slot, which the first ranked takes.
    """
    plan = resolved_plan(manifest_item("first"), manifest_item("second"))
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.queue_of_the_day.tasks == (ranked.tasks[0],)


def test_the_days_queue_lists_tasks_in_the_order_of_the_policys_slots():
    """
    The policy lists the pull request stages' slots before the startable items', though
    the bug to start ranks first.
    """
    plan = resolved_plan(
        manifest_item("new-bug", kind=ItemKind.BUG.value),
        manifest_item(
            "open-feature",
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=PULL_REQUEST_NUMBER,
        ),
    )
    open_pull_request_on(plan.plan.items[1], draft=True)
    ranked = ranker().rank([repository_work(plan)])
    assert [entry.task.item.identifier for entry in ranked.tasks] == [
        "new-bug",
        "open-feature",
    ]
    assert ranked.queue_of_the_day.tasks == (ranked.tasks[1], ranked.tasks[0])


def test_the_days_queue_passes_over_a_task_that_would_exceed_the_point_budget():
    """
    The budget is 5 points and the first large bug takes 4, so the second is passed over
    for the small feature ranked after it.
    """
    policy = ranking_policy()
    plan = resolved_plan(
        *(
            manifest_item(
                identifier,
                kind=kind.value,
                status=ItemStatus.IN_PROGRESS.value,
                pull_request_number=PULL_REQUEST_NUMBER,
                size=size,
            )
            for identifier, kind, size in (
                ("large-bug", ItemKind.BUG, "L"),
                ("also-large-bug", ItemKind.BUG, "L"),
                ("small-feature", ItemKind.FEATURE, "S"),
            )
        )
    )
    for item in plan.plan.items:
        open_pull_request_on(item, draft=True)
    queue = ranker().rank([repository_work(plan)]).queue_of_the_day
    assert [entry.task.item.identifier for entry in queue.tasks] == [
        "large-bug",
        "small-feature",
    ]
    assert queue.points == (
        policy.size_bucket_named("L").points + policy.size_bucket_named("S").points
    )


def test_the_days_queue_names_the_slots_no_task_source_fills():
    """
    The policy gives ``reading`` a slot, which the ranking has no source for.
    """
    ranked = ranker().rank([repository_work(resolved_plan(manifest_item("a")))])
    assert ranked.queue_of_the_day.slots_without_source == ("reading",)


def test_a_ranked_startable_item_holds_the_policys_judgement():
    """
    The ranked task pairs the task with its size bucket and findings.
    """
    policy = ranking_policy()
    plan = resolved_plan(manifest_item("a", size="S"))
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks == (
        RankedTask(
            StartableItemTask(REPOSITORY, plan.plan, plan.plan.items[0]),
            policy.size_bucket_named("S"),
            (),
        ),
    )
