"""
Tests for :mod:`basstler.plan.deferred_dependencies`: the items a plan leaves depending
on a deferred item.
"""

from __future__ import annotations

from basstler.plan.deferred_dependencies import (
    DeferredDependency,
    DeferredDependencyReport,
)
from basstler.plan.dependencies import ItemReference, PlanDirectory, PlanReference
from basstler.plan.model import ItemStatus, ManifestKey, PlanDocument, PlanManifest
from basstler.plan.structure import Item

from basstler_testing.manifest_builders import manifest_item
from basstler_testing.plan.deferred_plans import (
    DeferredDependencyPlan,
    DeferringPlanItem,
    WaitingPlanItem,
    deferred_dependency_plan_directory,
)

# %% the pairs a report names

DEFERRING = DeferredDependencyPlan.DEFERRING
"""
The plan whose save is reported on.
"""

WAITING = DeferredDependencyPlan.WAITING
"""
The other plan of the directory.
"""

PARKED_DEPENDENCIES = (
    DEFERRING.reference(DeferringPlanItem.GROUNDWORK),
    WAITING.reference(WaitingPlanItem.SHARED_BASE),
)
"""
What :attr:`DeferringPlanItem.PARKED` depends on, each as ``<plan-id>/<item-id>``.
"""


def test_a_report_names_each_item_depending_on_a_deferred_item():
    """
    The plan's own dependents come first, then other plans' dependents of its deferred
    items.
    """
    report = DeferredDependencyReport(
        DEFERRING.plan, deferred_dependency_plan_directory()
    )

    assert report.deferred_dependencies == [
        DeferredDependency(
            dependent=DEFERRING.reference(DeferringPlanItem.WAITING_HERE),
            deferred=DEFERRING.reference(DeferringPlanItem.PARKED),
            deferred_dependencies=PARKED_DEPENDENCIES,
        ),
        DeferredDependency(
            dependent=DEFERRING.reference(DeferringPlanItem.WAITING_ON_ELSEWHERE),
            deferred=WAITING.reference(WaitingPlanItem.ELSEWHERE_PARKED),
            deferred_dependencies=(),
        ),
        DeferredDependency(
            dependent=WAITING.reference(WaitingPlanItem.WAITING_THERE),
            deferred=DEFERRING.reference(DeferringPlanItem.PARKED),
            deferred_dependencies=PARKED_DEPENDENCIES,
        ),
    ]


def test_a_report_without_the_plans_directory_names_only_the_plan_s_own_items():
    """
    Without the other plans, neither a deferred item of theirs nor their items are
    known.
    """
    report = DeferredDependencyReport(DEFERRING.plan)

    assert report.deferred_dependencies == [
        DeferredDependency(
            dependent=DEFERRING.reference(DeferringPlanItem.WAITING_HERE),
            deferred=DEFERRING.reference(DeferringPlanItem.PARKED),
            deferred_dependencies=PARKED_DEPENDENCIES,
        ),
    ]


def test_a_report_on_a_plan_whose_items_depend_on_nothing_deferred_names_nothing():
    """
    An item depending only on items that are not deferred is no pair.
    """
    plan = DEFERRING.plan
    plan.items = [
        item
        for item in plan.items
        if item.identifier
        in (DeferringPlanItem.GROUNDWORK, DeferringPlanItem.UNAFFECTED)
    ]

    assert DeferredDependencyReport(plan).deferred_dependencies == []


# %% a dependency on a whole plan


WHOLE_PLAN_DEPENDENT = "waiting-on-the-whole-plan"
"""
An item of the waiting plan depending on every item of the deferring plan.
"""


def whole_plan_dependent() -> Item:
    """
    :return: :data:`WHOLE_PLAN_DEPENDENT`, depending on ``deferring-plan/*``.
    """
    return Item(
        title="Waits on the whole deferring plan",
        branch=None,
        track="track-1",
        status=ItemStatus.NOT_STARTED,
        id=WHOLE_PLAN_DEPENDENT,
        depends_on=[PlanReference(plan_id=DEFERRING).text],
    )


def test_a_report_names_an_item_depending_on_a_plan_holding_a_deferred_item():
    """
    An item depending on every item of a plan depends on that plan's deferred items.
    """
    plan = WAITING.plan
    plan.items = [whole_plan_dependent()]
    report = DeferredDependencyReport(plan, deferred_dependency_plan_directory())

    assert report.dependents_in_plan == [
        DeferredDependency(
            dependent=WAITING.reference(WHOLE_PLAN_DEPENDENT),
            deferred=DEFERRING.reference(DeferringPlanItem.PARKED),
            deferred_dependencies=PARKED_DEPENDENCIES,
        )
    ]


def test_a_report_names_another_plan_s_item_depending_on_the_whole_plan(tmp_path):
    """
    Another plan's item depending on every item of the reported plan depends on each of
    its deferred items.
    """
    for plan_id in DeferredDependencyPlan:
        manifest = PlanManifest.from_file(plan_id.manifest)
        if plan_id is WAITING:
            items = manifest.content[ManifestKey.ITEMS.key]
            items.append(
                manifest_item(
                    WHOLE_PLAN_DEPENDENT,
                    depends_on=[PlanReference(plan_id=DEFERRING).text],
                )
            )
        (tmp_path / plan_id).mkdir()
        manifest.write(tmp_path / plan_id / PlanDocument.MANIFEST)
    report = DeferredDependencyReport(DEFERRING.plan, PlanDirectory(tmp_path))

    assert report.dependents_in_other_plans == [
        DeferredDependency(
            dependent=WAITING.reference(dependent),
            deferred=DEFERRING.reference(DeferringPlanItem.PARKED),
            deferred_dependencies=PARKED_DEPENDENCIES,
        )
        for dependent in (WaitingPlanItem.WAITING_THERE, WHOLE_PLAN_DEPENDENT)
    ]


# %% how a pair reads


def test_a_pair_names_the_deferred_item_as_the_dependent_s_manifest_writes_it():
    """
    Within the dependent's own plan an item is its bare id; in another plan it is
    ``<plan-id>/<item-id>``.
    """
    pair = DeferredDependency(
        dependent=WAITING.reference(WaitingPlanItem.WAITING_THERE),
        deferred=DEFERRING.reference(DeferringPlanItem.PARKED),
        deferred_dependencies=PARKED_DEPENDENCIES,
    )

    assert pair.text == (
        f"{WAITING}/{WaitingPlanItem.WAITING_THERE} depends on "
        f"{DEFERRING}/{DeferringPlanItem.PARKED}, which is deferred and depends on "
        f"{DEFERRING}/{DeferringPlanItem.GROUNDWORK}, {WaitingPlanItem.SHARED_BASE}"
    )


def test_a_pair_whose_deferred_item_depends_on_nothing_says_so():
    """
    A deferred item with no dependencies of its own leaves nothing to depend on instead.
    """
    pair = DeferredDependency(
        dependent=DEFERRING.reference(DeferringPlanItem.WAITING_HERE),
        deferred=DEFERRING.reference(DeferringPlanItem.PARKED),
        deferred_dependencies=(),
    )

    assert pair.text == (
        f"{DEFERRING}/{DeferringPlanItem.WAITING_HERE} depends on "
        f"{DeferringPlanItem.PARKED}, which is deferred and depends on nothing"
    )


# %% writing a reference for a plan's manifest


def test_a_reference_into_the_writing_plan_is_written_bare():
    """
    A manifest names an item of its own plan by its bare id.
    """
    reference = DEFERRING.reference(DeferringPlanItem.PARKED)

    assert reference.written_in(DEFERRING) == ItemReference(
        item_identifier=DeferringPlanItem.PARKED
    )


def test_a_reference_into_another_plan_keeps_its_plan():
    """
    A manifest names an item of another plan as ``<plan-id>/<item-id>``.
    """
    reference = DEFERRING.reference(DeferringPlanItem.PARKED)

    assert reference.written_in(WAITING) == reference


def test_a_bare_reference_is_placed_in_the_plan_that_wrote_it():
    """
    A bare entry names an item of the plan whose manifest wrote it.
    """
    reference = ItemReference(item_identifier=DeferringPlanItem.PARKED)

    assert reference.qualified_in(DEFERRING) == DEFERRING.reference(
        DeferringPlanItem.PARKED
    )
