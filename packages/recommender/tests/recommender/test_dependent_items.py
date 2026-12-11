"""
Tests for basstler.recommender.dependent_items: how many committed items wait on an
item, which is its leverage.
"""

from __future__ import annotations

import pytest

from basstler.github.pull_request_state import LiveState
from basstler.plan.dependencies import DependencyResolver, PlanDirectory
from basstler.plan.model import ItemStatus
from basstler.recommender.dependent_items import DependentItems

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.fixture_plans import (
    FixturePlanId,
    ForeignItemId,
    foreign_reference,
    whole_plan_reference,
)
from basstler_testing.manifest_builders import manifest_item

from .ranked_work_builders import resolved_plan

# %% within one plan


def chain_of_three(last_status: ItemStatus = ItemStatus.NOT_STARTED):
    """
    :param last_status: The status of the last item of the chain.
    :return: A plan whose ``c`` depends on ``b``, which depends on ``a``.
    """
    return resolved_plan(
        manifest_item("a"),
        manifest_item("b", depends_on=["a"]),
        manifest_item("c", depends_on=["b"], status=last_status.value),
    )


@pytest.mark.parametrize(
    ("item_identifier", "waiting_count"), [("a", 2), ("b", 1), ("c", 0)]
)
def test_items_wait_on_an_item_directly_and_through_other_items(
    item_identifier, waiting_count
):
    """
    ``c`` waits on ``a`` through ``b``.
    """
    plan = chain_of_three()
    dependents = DependentItems.from_plans([plan])
    item = plan.plan.items_by_identifier[item_identifier]
    assert dependents.count_committed_items_waiting_on(plan.plan, item) == waiting_count


@pytest.mark.parametrize(
    ("last_status", "waiting_count"),
    [
        (ItemStatus.NOT_STARTED, 2),
        (ItemStatus.IN_PROGRESS, 2),
        (ItemStatus.BLOCKED, 2),
        (ItemStatus.DEFERRED, 1),
        (ItemStatus.DONE, 1),
    ],
)
def test_only_an_item_still_to_be_done_counts_as_waiting(last_status, waiting_count):
    """
    Of the two items behind ``a``, the last counts unless it landed or was set aside.
    """
    plan = chain_of_three(last_status)
    dependents = DependentItems.from_plans([plan])
    first = plan.plan.items_by_identifier["a"]
    assert (
        dependents.count_committed_items_waiting_on(plan.plan, first) == waiting_count
    )


def test_an_item_whose_pull_request_merged_does_not_count_as_waiting():
    """
    A merged pull request lands the item whatever its manifest status says.
    """
    plan = chain_of_three()
    plan.plan.items_by_identifier["c"].live_state = LiveState.MERGED
    dependents = DependentItems.from_plans([plan])
    first = plan.plan.items_by_identifier["a"]
    assert dependents.count_committed_items_waiting_on(plan.plan, first) == 1


# %% across plans


def test_an_item_of_another_plan_counts_as_waiting():
    """
    The plan under test's item depends on an item of the fixture's other plan.
    """
    plan_directory = PlanDirectory(DatasetLocation.PLANS.value)
    other_plan = DependencyResolver(
        plan_directory.plan(FixturePlanId.OTHER), plan_directory
    )
    depending_plan = resolved_plan(
        manifest_item("a", depends_on=[foreign_reference(ForeignItemId.NOT_STARTED)]),
        plan_directory=plan_directory,
    )
    dependents = DependentItems.from_plans([other_plan, depending_plan])
    depended_on = other_plan.plan.items_by_identifier[ForeignItemId.NOT_STARTED]
    assert (
        dependents.count_committed_items_waiting_on(other_plan.plan, depended_on) == 1
    )


@pytest.mark.parametrize(
    "item_identifier", [ForeignItemId.TRIAL_DONE, ForeignItemId.TRIAL_NOT_STARTED]
)
def test_an_item_depending_on_a_whole_plan_waits_on_every_item_of_it(
    item_identifier: ForeignItemId,
):
    """
    The plan under test's item depends on the whole of the fixture's experiment plan.
    """
    plan_directory = PlanDirectory(DatasetLocation.PLANS.value)
    experiment_plan = DependencyResolver(
        plan_directory.plan(FixturePlanId.EXPERIMENT), plan_directory
    )
    depending_plan = resolved_plan(
        manifest_item("a", depends_on=[whole_plan_reference()]),
        plan_directory=plan_directory,
    )
    dependents = DependentItems.from_plans([experiment_plan, depending_plan])
    depended_on = experiment_plan.plan.items_by_identifier[item_identifier]
    assert (
        dependents.count_committed_items_waiting_on(experiment_plan.plan, depended_on)
        == 1
    )
