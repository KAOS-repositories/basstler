"""
Tests for basstler.recommender.work_ranker: the order the policy ranks tasks in, what a
ranked task says of itself, and how the day's queue is filled.
"""

from __future__ import annotations

import dataclasses

from basstler.github.states import CombinedCheckState
from basstler.plan.exceptions import UnknownManifestValue
from basstler.plan.model import ItemStatus, ManifestKey
from basstler.plan.work_classification import WorkKind
from basstler.recommender.exceptions import (
    ItemLacksRankingKey,
    ItemServesNoFocusArea,
    TaskExceedsPointBudgetOfTheDay,
)
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.recommender.task_source import (
    PullRequestStageSource,
    RepositoryWork,
    StartableItemSource,
)
from basstler.recommender.work_ranker import (
    DayOfOneFocusArea,
    DayOfOneKind,
    DiverseDay,
    QueueOfTheDay,
    RankedWork,
    WorkRanker,
)
from basstler.recommender.work_task import (
    IssueTask,
    StartableItemTask,
    WaitingReason,
    WaitingWork,
)

from basstler.text_file import TextFile
from basstler_testing.constants.paths import PriorityPolicyFile
from basstler_testing.manifest_builders import manifest_item

from .ranked_work_builders import (
    PULL_REQUEST_NUMBER,
    REPOSITORY,
    RecordedIssues,
    open_pull_request_on,
    ranking_policy,
    repository_work,
    resolved_plan,
)


def ranker() -> WorkRanker:
    """
    :return: A ranker by the dataset's ranking policy that draws no issues.
    """
    return WorkRanker(
        ranking_policy(), (PullRequestStageSource(), StartableItemSource())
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
    return [entry.item.identifier for entry in ranked.tasks]


# %% the order


def test_tasks_rank_by_the_policys_kind_order_first():
    """
    The policy ranks a bug before maintenance before a feature, whatever the plan's
    order.
    """
    assert ranked_identifiers(
        manifest_item("feature", kind=WorkKind.FEATURE.value),
        manifest_item("maintenance", kind=WorkKind.MAINTENANCE.value),
        manifest_item("bug", kind=WorkKind.BUG.value),
    ) == ["bug", "maintenance", "feature"]


def test_a_task_of_no_kind_ranks_after_every_kind():
    """
    An item saved before kinds existed names none.
    """
    assert ranked_identifiers(
        manifest_item("kindless", kind=None),
        manifest_item("feature", kind=WorkKind.FEATURE.value),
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
        manifest_item("new-bug", kind=WorkKind.BUG.value),
    ) == ["new-bug", "open-feature"]


def open_pull_requests_ranked(**review_counts: int | None) -> list[str]:
    """
    :param review_counts: How many reviews the open draft pull request of each item
        has, by the item's id, in the plan's order; the first item has an item waiting
        on it.
    :return: The ranked tasks' item ids, first ranked first.
    """
    plan = resolved_plan(
        *(
            manifest_item(
                identifier,
                status=ItemStatus.IN_PROGRESS.value,
                pull_request_number=PULL_REQUEST_NUMBER,
            )
            for identifier in review_counts
        ),
        manifest_item("waiting", depends_on=[next(iter(review_counts))]),
    )
    for item, review_count in zip(
        plan.plan.items, review_counts.values(), strict=False
    ):
        open_pull_request_on(item, draft=True, review_count=review_count)
    ranked = ranker().rank([repository_work(plan)])
    return [entry.item.identifier for entry in ranked.tasks]


def test_a_pull_request_reviewed_before_ranks_before_one_never_reviewed():
    """
    The reviewed one ranks first though an item waits on the other.
    """
    assert open_pull_requests_ranked(unreviewed=0, reviewed=2) == [
        "reviewed",
        "unreviewed",
    ]


def test_a_pull_request_whose_reviews_were_not_read_ranks_as_never_reviewed():
    """
    Unread reviews are not taken as a review.
    """
    assert open_pull_requests_ranked(unread=None, reviewed=1) == ["reviewed", "unread"]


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


def test_each_ranked_task_holds_its_place_the_first_ranked_first():
    """
    Nothing tells the two items apart, so they keep their plan's order.
    """
    ranked = ranker().rank(
        [
            repository_work(
                resolved_plan(manifest_item("first"), manifest_item("second"))
            )
        ]
    )
    assert [task.rank for task in ranked.tasks] == [1, 2]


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
    plan = resolved_plan(
        manifest_item("a", size="XXL"),
        focus=list(ranking_policy().focus_area_names),
    )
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
    plan = resolved_plan(manifest_item("a", size="S"), focus=[declared, "undeclared"])
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks[0].findings == (
        UnknownManifestValue(ManifestKey.FOCUS, "undeclared", "a"),
    )


def test_an_item_serving_no_focus_area_is_a_finding_naming_the_policys_areas():
    """
    Neither the item nor its plan names a focus, though the policy declares areas.
    """
    policy = ranking_policy()
    plan = resolved_plan(manifest_item("a", size="S"))
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks[0].findings == (
        ItemServesNoFocusArea("a", policy.focus_area_names),
    )


def test_an_item_naming_no_kind_is_a_finding_saying_which_kinds_it_takes():
    """
    The item is sized, so its missing kind is its only finding.
    """
    plan = resolved_plan(
        manifest_item("a", kind=None, size="S"),
        focus=list(ranking_policy().focus_area_names),
    )
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks[0].findings == (
        ItemLacksRankingKey("a", ManifestKey.KIND, tuple(WorkKind)),
    )


def test_an_item_nothing_sizes_is_a_finding_naming_the_policys_buckets():
    """
    The item has a kind, so its missing size is its only finding.
    """
    policy = ranking_policy()
    plan = resolved_plan(manifest_item("a"), focus=list(policy.focus_area_names))
    ranked = ranker().rank([repository_work(plan)])
    assert ranked.tasks[0].findings == (
        ItemLacksRankingKey(
            "a", ManifestKey.SIZE, tuple(bucket.name for bucket in policy.size_buckets)
        ),
    )


# %% a pull request that only needs merging


def plan_with_a_pull_request_to_merge():
    """
    :return: A plan of a bug to start and a large feature whose ready pull request has
        passed checks, no unresolved thread and no reviewer asked for.
    """
    plan = resolved_plan(
        manifest_item("new-bug", kind=WorkKind.BUG.value, size="S"),
        manifest_item(
            "to-merge",
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=PULL_REQUEST_NUMBER,
            size="L",
        ),
    )
    open_pull_request_on(
        plan.plan.items[1],
        check_state=CombinedCheckState.SUCCESS,
        unresolved_review_thread_count=0,
        requested_reviewers=[],
        merges_into_default_branch=True,
    )
    return plan


def test_a_pull_request_that_only_needs_merging_ranks_before_every_kind():
    """
    The feature to merge ranks before the bug to start, against the kind order.
    """
    ranked = ranker().rank([repository_work(plan_with_a_pull_request_to_merge())])
    assert [entry.item.identifier for entry in ranked.tasks] == ["to-merge", "new-bug"]


def test_merging_counts_no_points_whatever_the_size_of_the_change():
    """
    The pull request to merge is large, and merging it takes no effort.
    """
    ranked = ranker().rank([repository_work(plan_with_a_pull_request_to_merge())])
    assert ranked.tasks[0].points == 0


# %% open issues


def test_an_issue_nobody_is_assigned_to_ranks_as_a_bug():
    """
    It ranks before starting a feature and after a bug with an open pull request.
    """
    unassigned = RecordedIssues.read().unassigned
    plan = resolved_plan(
        manifest_item("feature"),
        manifest_item(
            "open-bug",
            kind=WorkKind.BUG.value,
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=PULL_REQUEST_NUMBER,
        ),
    )
    open_pull_request_on(plan.plan.items[1], draft=True)
    ranked = WorkRanker(ranking_policy()).rank(
        [repository_work(plan, issues=(unassigned,))]
    )
    assert [entry.title for entry in ranked.tasks] == [
        plan.plan.items[1].title,
        unassigned.title,
        plan.plan.items[0].title,
    ]


# %% waiting work


def test_waiting_work_is_listed_and_never_ranked():
    """
    The issue assigned to someone else waits; the unassigned one is the only task.
    """
    issues = RecordedIssues.read()
    unassigned, assigned = issues.unassigned, issues.assigned_to_another
    ranked = WorkRanker(ranking_policy()).rank(
        [repository_work(issues=(unassigned, assigned))]
    )
    assert [entry.root_persistent_entity for entry in ranked.tasks] == [
        IssueTask(REPOSITORY, unassigned)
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
    assert ranked.diverse_day.tasks == [ranked.tasks[0]]


def test_the_days_queue_lists_tasks_in_the_order_of_the_policys_slots():
    """
    The policy lists the pull request stages' slots before the startable items', though
    the bug to start ranks first.
    """
    plan = resolved_plan(
        manifest_item("new-bug", kind=WorkKind.BUG.value),
        manifest_item(
            "open-feature",
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=PULL_REQUEST_NUMBER,
        ),
    )
    open_pull_request_on(plan.plan.items[1], draft=True)
    ranked = ranker().rank([repository_work(plan)])
    assert [entry.item.identifier for entry in ranked.tasks] == [
        "new-bug",
        "open-feature",
    ]
    assert ranked.diverse_day.tasks == [ranked.tasks[1], ranked.tasks[0]]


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
                ("large-bug", WorkKind.BUG, "L"),
                ("also-large-bug", WorkKind.BUG, "L"),
                ("small-feature", WorkKind.FEATURE, "S"),
            )
        )
    )
    for item in plan.plan.items:
        open_pull_request_on(item, draft=True)
    queue = ranker().rank([repository_work(plan)]).diverse_day
    assert [entry.item.identifier for entry in queue.tasks] == [
        "large-bug",
        "small-feature",
    ]
    assert queue.day_points == (
        policy.size_bucket_named("L").points + policy.size_bucket_named("S").points
    )


def test_the_days_queue_names_the_slots_no_task_source_fills():
    """
    The policy gives ``reading`` a slot, which the ranking has no source for.
    """
    work = repository_work(resolved_plan(manifest_item("a")))
    ranked = WorkRanker(ranking_policy()).rank([work])
    assert ranked.diverse_day.slots_without_source == ("reading",)


def large_bug_and_small_feature(budget_fits_large: bool):
    """
    :param budget_fits_large: Whether the day's budget holds the large bug.
    :return: A ranker and the work of a plan with a large bug's and a small feature's
        open draft pull requests.
    """
    policy = ranking_policy()
    large = policy.size_bucket_named("L")
    budget = large.points if budget_fits_large else large.points - 1
    policy = dataclasses.replace(
        policy,
        daily_queue=dataclasses.replace(
            policy.daily_queue, maximum_point_budget_for_the_day=budget
        ),
    )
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
                ("large-bug", WorkKind.BUG, "L"),
                ("small-feature", WorkKind.FEATURE, "S"),
            )
        ),
        focus=list(policy.focus_area_names),
    )
    for item in plan.plan.items:
        open_pull_request_on(item, draft=True)
    return WorkRanker(policy, (PullRequestStageSource(),)), repository_work(plan)


def test_a_task_above_the_whole_budget_takes_the_day_by_itself():
    """
    The large bug ranks first and counts one point more than the day's budget.
    """
    ranker_over_budget, work = large_bug_and_small_feature(budget_fits_large=False)
    queue = ranker_over_budget.rank([work]).diverse_day
    assert [entry.item.identifier for entry in queue.tasks] == ["large-bug"]


def test_a_task_above_the_whole_budget_is_a_finding():
    """
    The finding names the task's points and the budget they exceed.
    """
    ranker_over_budget, work = large_bug_and_small_feature(budget_fits_large=False)
    large_bug = ranker_over_budget.rank([work]).tasks[0]
    budget = ranker_over_budget.policy.daily_queue.maximum_point_budget_for_the_day
    assert large_bug.findings == (
        TaskExceedsPointBudgetOfTheDay(large_bug.points, budget),
    )


def test_a_task_the_budget_holds_is_no_finding():
    """
    The large bug counts exactly the day's budget.
    """
    ranker_within_budget, work = large_bug_and_small_feature(budget_fits_large=True)
    assert ranker_within_budget.rank([work]).tasks[0].findings == ()


def test_a_ranked_startable_item_holds_the_policys_judgement():
    """
    The ranked task is a role of the task as the policy judges it, with its size bucket
    and findings.
    """
    policy = ranking_policy()
    plan = resolved_plan(
        manifest_item("a", size="S"), focus=list(policy.focus_area_names)
    )
    (ranked,) = ranker().rank([repository_work(plan)]).tasks
    assert ranked.root_persistent_entity == StartableItemTask(
        REPOSITORY, plan.plan, plan.plan.items[0]
    )
    assert ranked.size_bucket == policy.size_bucket_named("S")
    assert ranked.findings == ()


# %% the day's choices


def focus_balance_policy() -> PriorityPolicy:
    """
    :return: The dataset's policy of three focus areas, one taking half of each week.
    """
    return PriorityPolicy.from_yaml(
        TextFile(PriorityPolicyFile.FOCUS_BALANCE.value).read()
    )


def work_of_three_focus_areas(policy: PriorityPolicy) -> RepositoryWork:
    """
    :param policy: The policy declaring the three areas, phd first.
    :return: Four small bugs serving phd, which rank first, then two small features each
        serving tooling and startup.
    """
    phd, tooling, startup = (area.name for area in policy.focus_areas)
    return repository_work(
        *(
            resolved_plan(
                *(
                    manifest_item(f"{area}-{number}", kind=kind.value, size="S")
                    for number in range(1, count + 1)
                ),
                id=f"{area}-plan",
                focus=[area],
            )
            for area, kind, count in (
                (phd, WorkKind.BUG, 4),
                (tooling, WorkKind.FEATURE, 2),
                (startup, WorkKind.FEATURE, 2),
            )
        )
    )


def ranked_over_three_focus_areas() -> tuple[PriorityPolicy, RankedWork]:
    """
    :return: The focus balance policy and the ranking of the work of its three areas.
    """
    policy = focus_balance_policy()
    ranker_of_new_items = WorkRanker(policy, (StartableItemSource(),))
    return policy, ranker_of_new_items.rank([work_of_three_focus_areas(policy)])


def identifiers_in(queue: QueueOfTheDay) -> list[str]:
    """
    :param queue: One day's queue.
    :return: Its tasks' item ids, in the queue's order.
    """
    return [entry.item.identifier for entry in queue.tasks]


def day_queue_of(ranked: RankedWork, choice) -> QueueOfTheDay:
    """
    :param ranked: A ranking.
    :param choice: One of the days it offers.
    :return: That day's queue.
    """
    [queue] = [queue for queue in ranked.day_queues if queue.choice == choice]
    return queue


def test_the_day_is_offered_diverse_then_by_each_focus_area_then_by_each_kind():
    policy, ranked = ranked_over_three_focus_areas()
    assert [queue.choice for queue in ranked.day_queues] == [
        DiverseDay(policy.weekly_targets),
        *(DayOfOneFocusArea(area.name) for area in policy.focus_areas),
        *(DayOfOneKind(kind) for kind in policy.kind_order),
    ]


def test_the_diverse_day_is_the_queue_the_diverse_choice_fills():
    """
    The diverse day is found by what it picks its tasks by, wherever it is listed.
    """
    policy, ranked = ranked_over_three_focus_areas()
    assert ranked.diverse_day == day_queue_of(ranked, DiverseDay(policy.weekly_targets))


def test_a_diverse_day_alternates_focus_areas_toward_their_weekly_shares():
    """
    Phd's four bugs rank first, but phd takes half of the week and the other two areas
    share the rest, so the day's four tasks are two of phd's and one of each other's.
    """
    policy, ranked = ranked_over_three_focus_areas()
    assert identifiers_in(ranked.diverse_day) == [
        "phd-1",
        "tooling-1",
        "startup-1",
        "phd-2",
    ]


def test_a_diverse_day_over_tasks_serving_no_area_keeps_the_ranking_order():
    """
    Tasks that all serve no area are one area, taken first ranked first.
    """
    plan = resolved_plan(*(manifest_item(name) for name in ("a", "b", "c")))
    ranked = WorkRanker(focus_balance_policy(), (StartableItemSource(),)).rank(
        [repository_work(plan)]
    )
    assert ranked.diverse_day.tasks == list(ranked.tasks)


def test_a_day_of_one_focus_area_holds_only_the_tasks_serving_it():
    policy, ranked = ranked_over_three_focus_areas()
    tooling = policy.focus_areas[1].name
    assert identifiers_in(day_queue_of(ranked, DayOfOneFocusArea(tooling))) == [
        "tooling-1",
        "tooling-2",
    ]


def test_a_day_of_one_kind_holds_only_the_tasks_of_that_kind():
    policy, ranked = ranked_over_three_focus_areas()
    assert identifiers_in(day_queue_of(ranked, DayOfOneKind(WorkKind.FEATURE))) == [
        "tooling-1",
        "tooling-2",
        "startup-1",
        "startup-2",
    ]
