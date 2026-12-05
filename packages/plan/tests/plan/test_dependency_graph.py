"""
Tests for basstler.plan.dependency_graph: an item's dependents and the longest chain of
work through it.
"""

from __future__ import annotations

import pytest

from basstler.plan.dependencies import PlanDirectory
from basstler.plan.dependency_graph import DependencyGraph
from basstler.plan.model import PlanManifest
from basstler.plan.structure import Plan

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.plan_dataset import InfoPlanItemId

# %% the plan's graph


@pytest.fixture
def info_plan() -> Plan:
    """
    :return: The plan whose items form a chain of work beside a leaf.
    """
    return Plan.from_mapping(PlanManifest.from_file(DatasetLocation.INFO_PLAN).content)


@pytest.fixture
def dependency_graph(info_plan: Plan) -> DependencyGraph:
    """
    :return: The graph the plan's items reach, other plans included.
    """
    return DependencyGraph.of_plan(info_plan, PlanDirectory(DatasetLocation.PLANS))


@pytest.fixture
def remaining_work(
    info_plan: Plan, dependency_graph: DependencyGraph
) -> DependencyGraph:
    """
    :return: The graph of the plan's unfinished items alone.
    """
    return dependency_graph.restricted_to(
        [item.identifier for item in info_plan.items if not item.is_effectively_done()]
    )


# %% dependents


def test_the_dependents_of_an_item_are_the_items_naming_it(
    dependency_graph: DependencyGraph,
):
    assert dependency_graph.dependents_of(InfoPlanItemId.FINISHED) == [
        InfoPlanItemId.DESCRIBED,
        InfoPlanItemId.LEAF,
    ]


def test_the_transitive_dependents_include_the_items_waiting_through_another(
    dependency_graph: DependencyGraph,
):
    assert dependency_graph.transitive_dependents_of(InfoPlanItemId.DESCRIBED) == [
        InfoPlanItemId.WAITING,
        InfoPlanItemId.LAST,
    ]


# %% chains of work


def test_a_restricted_graph_holds_only_the_nodes_asked_for(
    remaining_work: DependencyGraph,
):
    assert list(remaining_work.node_indices_by_key) == [
        InfoPlanItemId.DESCRIBED,
        InfoPlanItemId.WAITING,
        InfoPlanItemId.LAST,
        InfoPlanItemId.LEAF,
    ]


def test_the_longest_chain_runs_in_the_order_its_work_is_done(
    remaining_work: DependencyGraph,
):
    assert remaining_work.longest_chain() == [
        InfoPlanItemId.DESCRIBED,
        InfoPlanItemId.WAITING,
        InfoPlanItemId.LAST,
    ]


@pytest.mark.parametrize(
    "item_identifier",
    [InfoPlanItemId.DESCRIBED, InfoPlanItemId.WAITING, InfoPlanItemId.LAST],
)
def test_the_chain_through_any_item_of_a_chain_is_the_whole_chain(
    remaining_work: DependencyGraph, item_identifier: InfoPlanItemId
):
    assert remaining_work.longest_chain_through(item_identifier) == [
        InfoPlanItemId.DESCRIBED,
        InfoPlanItemId.WAITING,
        InfoPlanItemId.LAST,
    ]


def test_the_chain_through_an_item_nothing_touches_is_the_item_alone(
    remaining_work: DependencyGraph,
):
    assert remaining_work.longest_chain_through(InfoPlanItemId.LEAF) == [
        InfoPlanItemId.LEAF
    ]
