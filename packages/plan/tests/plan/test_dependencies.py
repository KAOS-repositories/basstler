"""
Tests for :mod:`basstler.plan.dependencies`: parsing a ``depends_on`` entry and
resolving it through a plans directory.
"""

from __future__ import annotations

import pytest

from basstler.github.repository import PullRequestReference, Repository
from basstler.plan.dependencies import (
    DependencyReference,
    DependencyResolver,
    ItemReference,
    PlanDependency,
    PlanDirectory,
    PlanReference,
    UnresolvedDependency,
)
from basstler.plan.model import ManifestKey, PlanManifest

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.fixture_plans import (
    FixturePlanId,
    ForeignItemId,
    fixture_manifest,
    fixture_repository,
    foreign_reference,
    whole_plan_reference,
)
from basstler_testing.plan.deferred_plans import (
    DeferredDependencyPlan,
    DeferringPlanItem,
)
from basstler_testing.plan.first_plan import (
    ELSEWHERE_PULL_REQUEST,
    FIRST_PLAN,
    MERGED_PULL_REQUEST,
    OPEN_PULL_REQUEST,
)

# %% cross-plan references - parsing


def test_dependency_reference_reads_a_bare_item_id():
    reference = DependencyReference.from_text("a")
    assert reference == ItemReference(item_identifier="a")
    assert reference.names_another_plan is False


def test_dependency_reference_reads_a_plan_qualified_id():
    reference = DependencyReference.from_text(foreign_reference(ForeignItemId.READY))
    assert reference == ItemReference(
        item_identifier=ForeignItemId.READY, plan_id=FixturePlanId.OTHER
    )
    assert reference.names_another_plan is True


def test_dependency_reference_reads_every_item_of_another_plan():
    reference = DependencyReference.from_text(whole_plan_reference())
    assert reference == PlanReference(plan_id=FixturePlanId.EXPERIMENT)
    assert reference.names_another_plan is True


@pytest.mark.parametrize(
    "reference",
    [
        ItemReference(item_identifier="a"),
        ItemReference(item_identifier=ForeignItemId.READY, plan_id=FixturePlanId.OTHER),
        PlanReference(plan_id=FixturePlanId.EXPERIMENT),
    ],
)
def test_dependency_reference_text_round_trips(reference: DependencyReference):
    assert DependencyReference.from_text(reference.text) == reference


def test_dependency_reference_is_malformed_with_a_second_separator():
    # A third segment would have to mean something - a plan inside a plan - and
    # it means nothing, so it is refused rather than read as part of an id.
    reference = DependencyReference.from_text(
        DependencyReference.separator.join(
            [FixturePlanId.OTHER, ManifestKey.WAVE.key, ForeignItemId.READY]
        )
    )
    assert reference.is_well_formed is False


@pytest.mark.parametrize(
    "text",
    [
        f"{DependencyReference.separator}{PlanReference.every_item}",
        f"{DependencyReference.separator}{ForeignItemId.READY}",
        f"{FixturePlanId.OTHER}{DependencyReference.separator}",
    ],
)
def test_dependency_reference_is_malformed_with_an_empty_half(text: str):
    assert DependencyReference.from_text(text).is_well_formed is False


# %% cross-plan references - the plans directory


def test_plan_directory_reads_one_plans_manifest_by_id():
    directory = PlanDirectory(DatasetLocation.PLANS)
    plan = directory.plan(FixturePlanId.OTHER)
    manifest = fixture_manifest(FixturePlanId.OTHER)
    assert plan.title == manifest[ManifestKey.TITLE.key]
    assert plan.default_repository == fixture_repository(FixturePlanId.OTHER)


def test_plan_directory_reads_no_manifest_nothing_has_named():
    # One plan's page pulling in every other plan's contents is what the
    # per-plan size budget exists to prevent, so a plan nothing references is
    # never opened.
    directory = PlanDirectory(DatasetLocation.PLANS)
    directory.plan(FixturePlanId.OTHER)
    assert set(directory.plans_by_id) == {FixturePlanId.OTHER}


def test_plan_directory_resolves_an_item_by_reference():
    directory = PlanDirectory(DatasetLocation.PLANS)
    resolved = directory.resolve(
        DependencyReference.from_text(foreign_reference(ForeignItemId.READY))
    )
    assert resolved.item.identifier == ForeignItemId.READY
    assert resolved.plan.id == FixturePlanId.OTHER
    assert resolved.repository == Repository.parse(
        fixture_repository(FixturePlanId.OTHER)
    )


@pytest.mark.parametrize(
    "text",
    [
        foreign_reference(ForeignItemId.READY, FixturePlanId.ABSENT),
        foreign_reference(ForeignItemId.ABSENT),
    ],
)
def test_plan_directory_does_not_resolve_an_unknown_reference(text: str):
    directory = PlanDirectory(DatasetLocation.PLANS)
    resolved = directory.resolve(DependencyReference.from_text(text))
    assert resolved == UnresolvedDependency(
        reference=DependencyReference.from_text(text)
    )


def test_plan_directory_resolves_every_item_of_a_plan_by_reference():
    directory = PlanDirectory(DatasetLocation.PLANS)
    resolved = directory.resolve(PlanReference(plan_id=FixturePlanId.EXPERIMENT))
    assert resolved == PlanDependency(
        reference=PlanReference(plan_id=FixturePlanId.EXPERIMENT),
        plan=directory.plan(FixturePlanId.EXPERIMENT),
    )


def test_plan_directory_does_not_resolve_every_item_of_an_unknown_plan():
    directory = PlanDirectory(DatasetLocation.PLANS)
    reference = PlanReference(plan_id=FixturePlanId.ABSENT)
    assert directory.resolve(reference) == UnresolvedDependency(reference=reference)


def test_a_plan_dependency_leads_on_to_every_item_of_its_plan():
    """
    Each item of the plan depended on is named with that plan, in manifest order.
    """
    directory = PlanDirectory(DatasetLocation.PLANS)
    resolved = directory.resolve(PlanReference(plan_id=FixturePlanId.EXPERIMENT))
    assert resolved.onward_references == [
        ItemReference(item_identifier=item.identifier, plan_id=FixturePlanId.EXPERIMENT)
        for item in PlanManifest(fixture_manifest(FixturePlanId.EXPERIMENT)).items
    ]


@pytest.mark.parametrize(
    ("text", "names_experiment"),
    [
        (whole_plan_reference(), True),
        (foreign_reference(ForeignItemId.TRIAL_DONE, FixturePlanId.EXPERIMENT), True),
        (
            foreign_reference(
                ForeignItemId.TRIAL_NOT_STARTED, FixturePlanId.EXPERIMENT
            ),
            False,
        ),
        (foreign_reference(ForeignItemId.READY), False),
        (whole_plan_reference(FixturePlanId.OTHER), False),
        (foreign_reference(ForeignItemId.ABSENT), False),
    ],
)
def test_a_dependency_names_an_experiment_only_when_its_target_is_marked_one(
    text: str, names_experiment: bool
):
    resolved = PlanDirectory(DatasetLocation.PLANS).resolve(
        DependencyReference.from_text(text)
    )
    assert resolved.names_experiment is names_experiment


# %% the pull requests a plan's items name


def test_the_resolver_names_the_pull_request_of_every_item_that_has_one():
    """
    Each resolved item's pull request is named on the repository the item is opened on.
    """
    assert DependencyResolver(FIRST_PLAN).pull_request_references == [
        MERGED_PULL_REQUEST,
        OPEN_PULL_REQUEST,
        ELSEWHERE_PULL_REQUEST,
    ]


def test_the_resolver_names_the_pull_request_of_every_item_of_a_plan_depended_on():
    """
    A whole-plan entry names each of that plan's items' pull requests, on its plan's
    repository.
    """
    other_manifest = PlanManifest(fixture_manifest(FixturePlanId.OTHER))
    resolver = DependencyResolver(
        PlanDirectory(DatasetLocation.PLANS).plan(FixturePlanId.EXPERIMENT),
        PlanDirectory(DatasetLocation.PLANS),
    )
    resolver.resolve(whole_plan_reference(FixturePlanId.OTHER))
    assert resolver.pull_request_references == [
        PullRequestReference(
            Repository.parse(fixture_repository(FixturePlanId.OTHER)),
            item.pull_request_number,
        )
        for item in other_manifest.items
        if item.pull_request_number is not None
    ]


# %% deferred dependencies


@pytest.mark.parametrize(
    ("item_identifier", "is_deferred"),
    [
        (DeferringPlanItem.PARKED, True),
        (DeferringPlanItem.GROUNDWORK, False),
    ],
)
def test_a_dependency_is_deferred_when_the_item_it_names_is(
    item_identifier: str, is_deferred: bool
):
    """
    A dependency is deferred exactly when the item it resolves to is.
    """
    resolver = DependencyResolver(DeferredDependencyPlan.DEFERRING.plan)

    assert resolver.resolve(item_identifier).is_deferred is is_deferred


def test_an_unresolved_dependency_is_not_deferred():
    """
    An entry naming no item names no deferred item either.
    """
    assert (
        UnresolvedDependency(
            reference=ItemReference(item_identifier=ForeignItemId.ABSENT)
        ).is_deferred
        is False
    )
