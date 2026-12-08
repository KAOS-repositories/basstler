"""
Tests for what kind of work an item is, which focus it serves and how large it is
expected to be: the values ``plan.yaml`` accepts, and how an item's focus follows its
plan's.
"""

from __future__ import annotations


import pytest

from basstler.plan.exceptions import (
    InvalidFocus,
    ItemServesSeveralAreas,
    MissingRequiredKey,
    PlanValidationError,
    UnknownManifestValue,
)
from basstler.plan.model import ManifestKey
from basstler.plan.structure import Plan
from basstler.plan.validation import PlanValidator
from basstler.plan.validation_configuration import ValidationConfiguration
from basstler.plan.work_classification import WorkKind, NewItemRequirement
from basstler.playbook.playbook import DefaultPlaybook

from basstler_testing.manifest_builders import manifest_item, minimal_plan

AREA = "research"
"""
An area of work a plan under test serves.
"""

OTHER_AREA = "tooling"
"""
A second area of work a plan under test serves.
"""

SIZE_BUCKET_NAME = "M"
"""
The size bucket an item under test is expected to fall in.
"""

# %% accepted values


@pytest.mark.parametrize("kind", list(WorkKind))
def test_validation_accepts_every_item_kind(kind):
    items = [manifest_item("a", kind=kind.value)]
    PlanValidator(minimal_plan(items=items)).validate()


def test_validation_accepts_several_focuses_on_one_plan():
    PlanValidator(minimal_plan(focus=[AREA, OTHER_AREA])).validate()


def test_validation_accepts_one_focus_on_an_item():
    items = [manifest_item("a", focus=OTHER_AREA)]
    PlanValidator(minimal_plan(focus=[AREA], items=items)).validate()


def test_validation_accepts_a_size_bucket_name_on_an_item():
    """
    Any name is accepted: which buckets exist is the priority policy's to say.
    """
    items = [manifest_item("a", size=SIZE_BUCKET_NAME)]
    PlanValidator(minimal_plan(items=items)).validate()


def test_validation_accepts_an_item_marked_as_an_experiment():
    items = [manifest_item("a", experiment=True)]
    PlanValidator(minimal_plan(items=items)).validate()


# %% refused values


def test_validation_rejects_an_experiment_mark_that_is_no_boolean():
    items = [manifest_item("a", experiment="yes")]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(
            key=ManifestKey.EXPERIMENT, value="yes", item_identifier="a"
        )
    ]


def test_validation_rejects_an_unknown_item_kind():
    items = [manifest_item("a", kind="chore")]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(key=ManifestKey.KIND, value="chore", item_identifier="a")
    ]


def test_validation_rejects_a_plan_focus_that_is_no_list():
    problems = PlanValidator(minimal_plan(focus=AREA)).problems
    assert problems == [InvalidFocus(value=AREA, item_identifier=None)]


def test_validation_rejects_a_plan_focus_entry_that_is_no_area_name():
    problems = PlanValidator(minimal_plan(focus=[AREA, 3])).problems
    assert problems == [InvalidFocus(value=[AREA, 3], item_identifier=None)]


def test_validation_rejects_an_item_focus_that_is_no_area_name():
    items = [manifest_item("a", focus=3)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [InvalidFocus(value=3, item_identifier="a")]


def test_validation_rejects_several_focuses_on_one_item():
    focus = [AREA, OTHER_AREA]
    items = [manifest_item("a", focus=focus)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [ItemServesSeveralAreas(item_identifier="a", areas=focus)]


def test_validation_rejects_an_item_size_that_is_no_bucket_name():
    """
    An item falls in one bucket, so a list of them is refused.
    """
    size = [SIZE_BUCKET_NAME]
    items = [manifest_item("a", size=size)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(key=ManifestKey.SIZE, value=size, item_identifier="a")
    ]


def test_a_rejected_classification_is_reported_with_the_other_problems():
    items = [manifest_item("a", kind="chore")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(focus=AREA, items=items)).validate()
    assert error.value.problems == [
        InvalidFocus(value=AREA, item_identifier=None),
        UnknownManifestValue(key=ManifestKey.KIND, value="chore", item_identifier="a"),
    ]


# %% a new item must say what kind it is


def test_a_save_requires_a_kind_on_an_item_the_saved_plan_lacks():
    items = [manifest_item("old", kind=None), manifest_item("new", kind=None)]
    validator = PlanValidator(
        minimal_plan(items=items), saved_item_identifiers=frozenset({"old"})
    )
    assert validator.problems == [MissingRequiredKey("new", ManifestKey.KIND)]


def test_a_save_accepts_a_new_item_that_has_a_kind():
    items = [manifest_item("new", kind=WorkKind.BUG.value)]
    PlanValidator(
        minimal_plan(items=items), saved_item_identifiers=frozenset()
    ).validate()


def test_a_playbook_without_the_requirement_leaves_the_kind_optional():
    playbook = DefaultPlaybook().without_components(*NewItemRequirement.defaults)
    items = [manifest_item("new", kind=None)]
    PlanValidator(
        minimal_plan(items=items),
        saved_item_identifiers=frozenset(),
        configuration=ValidationConfiguration.from_playbook(playbook),
    ).validate()


def test_the_default_playbook_requires_what_the_defaults_name():
    assert DefaultPlaybook().components_of(NewItemRequirement) == (
        NewItemRequirement.defaults
    )


# %% how a plan reads its classification


def test_an_item_without_a_focus_serves_its_plans():
    focus = [AREA, OTHER_AREA]
    plan = Plan.from_mapping(minimal_plan(focus=focus))
    assert plan.items[0].focus == focus


def test_an_item_focus_replaces_its_plans():
    items = [manifest_item("a", focus=OTHER_AREA)]
    plan = Plan.from_mapping(minimal_plan(focus=[AREA], items=items))
    assert plan.items[0].focus == [OTHER_AREA]


def test_an_item_and_plan_without_focus_serve_none():
    plan = Plan.from_mapping(minimal_plan())
    assert plan.items[0].focus == []


def test_an_item_reads_its_kind():
    items = [manifest_item("a", kind=WorkKind.BUG.value)]
    assert Plan.from_mapping(minimal_plan(items=items)).items[0].kind == WorkKind.BUG


def test_an_item_without_a_kind_has_none():
    items = [manifest_item("a", kind=None)]
    assert Plan.from_mapping(minimal_plan(items=items)).items[0].kind is None


@pytest.mark.parametrize(("experiment", "is_experiment"), [(True, True), (None, False)])
def test_an_item_reads_whether_it_is_an_experiment(experiment, is_experiment):
    """
    An item that does not say is no experiment.
    """
    items = [manifest_item("a", experiment=experiment)]
    plan = Plan.from_mapping(minimal_plan(items=items))
    assert plan.items[0].is_experiment is is_experiment


def test_an_item_reads_its_size_estimate():
    """
    The manifest's ``size`` is the item's estimate.
    """
    items = [manifest_item("a", size=SIZE_BUCKET_NAME)]
    plan = Plan.from_mapping(minimal_plan(items=items))
    assert plan.items[0].size_estimate == SIZE_BUCKET_NAME


def test_an_item_without_a_size_has_no_estimate():
    """
    The builders' item names no size.
    """
    assert Plan.from_mapping(minimal_plan()).items[0].size_estimate is None
