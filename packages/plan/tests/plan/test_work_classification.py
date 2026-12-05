"""
Tests for what kind of work an item is and which focus it serves: the values
``plan.yaml`` accepts, and how an item's focus follows its plan's.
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
from basstler.plan.work_classification import (
    FocusArea,
    ItemKind,
    NewItemRequirement,
)
from basstler.locations import ProjectLocation
from basstler.playbook.personal_playbook import PersonalPlaybook
from basstler.playbook.playbook import DefaultPlaybook

from basstler_testing.constants.paths import PlaybookSnippet
from basstler_testing.manifest_builders import manifest_item, minimal_plan
from basstler_testing.personal_playbook import PersonalPlaybookClone
from basstler_testing.plan.focus_areas import (
    DECLARED_AREAS,
    DeclaredArea,
    OtherDeclaredArea,
)

# %% areas a playbook declares


def validator_with_declared_areas(manifest):
    """
    :param manifest: The raw plan to validate.
    :return: A validator whose playbook declares :class:`DeclaredArea` and
        :class:`OtherDeclaredArea`.
    """
    return PlanValidator(manifest, configuration=DECLARED_AREAS)


def test_the_default_playbook_declares_no_focus_area():
    assert DefaultPlaybook().components_of(FocusArea) == ()


def test_an_area_is_named_after_its_class():
    assert OtherDeclaredArea.area_name == "other-declared"


# %% accepted values


@pytest.mark.parametrize("kind", list(ItemKind))
def test_validation_accepts_every_item_kind(kind):
    items = [manifest_item("a", kind=kind.value)]
    PlanValidator(minimal_plan(items=items)).validate()


def test_validation_accepts_several_declared_focuses_on_one_plan():
    focus = [DeclaredArea.area_name, OtherDeclaredArea.area_name]
    validator_with_declared_areas(minimal_plan(focus=focus)).validate()


def test_validation_accepts_one_declared_focus_on_an_item():
    items = [manifest_item("a", focus=OtherDeclaredArea.area_name)]
    focus = [DeclaredArea.area_name]
    validator_with_declared_areas(minimal_plan(focus=focus, items=items)).validate()


# %% refused values


def test_validation_rejects_an_unknown_item_kind():
    items = [manifest_item("a", kind="chore")]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(key=ManifestKey.KIND, value="chore", item_identifier="a")
    ]


def test_validation_rejects_any_focus_while_no_area_is_declared():
    items = [manifest_item("a", focus="anything")]
    problems = PlanValidator(minimal_plan(focus=["whatever"], items=items)).problems
    assert problems == [
        UnknownManifestValue(
            key=ManifestKey.FOCUS, value="whatever", item_identifier=None
        ),
        UnknownManifestValue(
            key=ManifestKey.FOCUS, value="anything", item_identifier="a"
        ),
    ]


def test_validation_rejects_a_plan_focus_outside_the_declared_areas():
    problems = validator_with_declared_areas(minimal_plan(focus=["hobby"])).problems
    assert problems == [
        UnknownManifestValue(key=ManifestKey.FOCUS, value="hobby", item_identifier=None)
    ]


def test_validation_rejects_an_item_focus_outside_the_declared_areas():
    items = [manifest_item("a", focus="hobby")]
    problems = validator_with_declared_areas(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(key=ManifestKey.FOCUS, value="hobby", item_identifier="a")
    ]


def test_validation_rejects_a_plan_focus_that_is_no_list():
    focus = DeclaredArea.area_name
    problems = PlanValidator(minimal_plan(focus=focus)).problems
    assert problems == [InvalidFocus(value=focus, item_identifier=None)]


def test_validation_rejects_an_item_focus_that_is_no_area_name():
    items = [manifest_item("a", focus=3)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [InvalidFocus(value=3, item_identifier="a")]


def test_validation_rejects_several_focuses_on_one_item():
    focus = [DeclaredArea.area_name, OtherDeclaredArea.area_name]
    items = [manifest_item("a", focus=focus)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [ItemServesSeveralAreas(item_identifier="a", areas=focus)]


def test_a_rejected_classification_is_reported_with_the_other_problems():
    items = [manifest_item("a", kind="chore")]
    with pytest.raises(PlanValidationError) as error:
        validator_with_declared_areas(
            minimal_plan(focus=["hobby"], items=items)
        ).validate()
    assert error.value.problems == [
        UnknownManifestValue(
            key=ManifestKey.FOCUS, value="hobby", item_identifier=None
        ),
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
    items = [manifest_item("new", kind=ItemKind.BUG.value)]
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


def test_a_playbook_declaring_areas_configures_them():
    areas = (DeclaredArea(), OtherDeclaredArea())
    playbook = DefaultPlaybook().with_components(*areas)
    configuration = ValidationConfiguration.from_playbook(playbook)
    assert configuration.focus_areas == areas


def test_a_project_configures_the_areas_its_approved_personal_playbook_declares(
    tmp_path,
):
    """
    The owner's own areas, kept on their notes branch, are accepted where they run it.
    """
    clone = PersonalPlaybookClone.create(tmp_path)
    PersonalPlaybook(clone.root).approve(
        clone.publish(PlaybookSnippet.FOCUS_AREAS / ProjectLocation.PLAYBOOK)
    )

    assert ValidationConfiguration.from_project(clone.root).focus_areas == (
        DECLARED_AREAS.focus_areas
    )


def test_a_project_declaring_no_playbook_is_configured_by_default(tmp_path):
    clone = PersonalPlaybookClone.create(tmp_path)
    clone.publish(PlaybookSnippet.FOCUS_AREAS / ProjectLocation.PLAYBOOK)

    assert ValidationConfiguration.from_project(clone.root) == (
        ValidationConfiguration()
    )


# %% how a plan reads its classification


def test_an_item_without_a_focus_serves_its_plans():
    focus = [DeclaredArea.area_name, OtherDeclaredArea.area_name]
    plan = Plan.from_mapping(minimal_plan(focus=focus))
    assert plan.items[0].focus == focus


def test_an_item_focus_replaces_its_plans():
    items = [manifest_item("a", focus=OtherDeclaredArea.area_name)]
    plan = Plan.from_mapping(minimal_plan(focus=[DeclaredArea.area_name], items=items))
    assert plan.items[0].focus == [OtherDeclaredArea.area_name]


def test_an_item_and_plan_without_focus_serve_none():
    plan = Plan.from_mapping(minimal_plan())
    assert plan.items[0].focus == []


def test_an_item_reads_its_kind():
    items = [manifest_item("a", kind=ItemKind.BUG.value)]
    assert Plan.from_mapping(minimal_plan(items=items)).items[0].kind == ItemKind.BUG


def test_an_item_without_a_kind_has_none():
    items = [manifest_item("a", kind=None)]
    assert Plan.from_mapping(minimal_plan(items=items)).items[0].kind is None
