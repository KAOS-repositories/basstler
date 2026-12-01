"""
Tests for what kind of work an item is and which focus it serves: the values
``plan.yaml`` accepts, and how an item's focus follows its plan's.
"""

from __future__ import annotations

import pytest

from basstler.plan.exceptions import (
    InvalidFocus,
    MisplacedLeverage,
    PlanValidationError,
    UnknownManifestValue,
)
from basstler.plan.model import ManifestKey
from basstler.plan.structure import Plan
from basstler.plan.validation import PlanValidator
from basstler.plan.work_classification import FocusArea, ItemKind, Leverage
from basstler.playbook.playbook import DefaultPlaybook

from basstler_testing.manifest_builders import manifest_item, minimal_plan

PHD, TOOLING, STARTUP, SIDE = (area.name for area in FocusArea.defaults)

# %% the areas of the default playbook


def test_the_default_playbook_offers_every_area_the_owner_works_in():
    assert DefaultPlaybook().components_of(FocusArea) == FocusArea.defaults


def test_only_tooling_carries_leverage_in_the_default_playbook():
    carrying = [
        area.name
        for area in DefaultPlaybook().components_of(FocusArea)
        if area.carries_leverage
    ]
    assert carrying == [
        area.name for area in FocusArea.defaults if area.carries_leverage
    ]


# %% accepted values


@pytest.mark.parametrize("kind", list(ItemKind))
def test_validation_accepts_every_item_kind(kind):
    items = [manifest_item("a", kind=kind.value)]
    PlanValidator(minimal_plan(items=items)).validate()


def test_validation_accepts_several_focuses_on_one_plan():
    focus = [STARTUP, TOOLING]
    PlanValidator(minimal_plan(focus=focus)).validate()


def test_validation_accepts_an_item_focus_overriding_its_plans():
    items = [manifest_item("a", focus=[SIDE])]
    PlanValidator(minimal_plan(focus=[PHD], items=items)).validate()


# %% refused values


def test_validation_rejects_an_unknown_item_kind():
    items = [manifest_item("a", kind="chore")]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(key=ManifestKey.KIND, value="chore", item_identifier="a")
    ]


def test_validation_rejects_an_unknown_plan_focus():
    problems = PlanValidator(minimal_plan(focus=["hobby"])).problems
    assert problems == [
        UnknownManifestValue(key=ManifestKey.FOCUS, value="hobby", item_identifier=None)
    ]


def test_validation_rejects_a_focus_that_is_no_list():
    items = [manifest_item("a", focus=PHD)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [InvalidFocus(value=PHD, item_identifier="a")]


def test_a_focus_that_is_no_list_does_not_also_misplace_the_leverage():
    items = [tooling_feature(focus=TOOLING)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [InvalidFocus(value=TOOLING, item_identifier="a")]


def test_an_unknown_kind_does_not_also_misplace_the_leverage():
    items = [tooling_feature(kind="chore")]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(key=ManifestKey.KIND, value="chore", item_identifier="a")
    ]


def test_validation_rejects_an_unknown_leverage():
    items = [
        manifest_item(
            "a",
            kind=ItemKind.FEATURE.value,
            focus=[TOOLING],
            leverage="huge",
        )
    ]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(
            key=ManifestKey.LEVERAGE, value="huge", item_identifier="a"
        )
    ]


# %% leverage belongs to tooling features


def tooling_feature(**overrides):
    """
    :param overrides: Keys replacing the tooling feature's own.
    :return: One raw item that is a tooling feature with a leverage.
    """
    fields = {
        "kind": ItemKind.FEATURE.value,
        "focus": [TOOLING],
        "leverage": Leverage.HIGH.value,
    }
    return manifest_item("a", **{**fields, **overrides})


def test_validation_accepts_leverage_on_a_tooling_feature():
    PlanValidator(minimal_plan(items=[tooling_feature()])).validate()


def test_validation_accepts_leverage_on_a_feature_whose_plan_is_tooling_and_startup():
    items = [
        manifest_item("a", kind=ItemKind.FEATURE.value, leverage=Leverage.LOW.value)
    ]
    focus = [STARTUP, TOOLING]
    PlanValidator(minimal_plan(focus=focus, items=items)).validate()


def test_validation_rejects_leverage_on_a_bug():
    items = [tooling_feature(kind=ItemKind.BUG.value)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [MisplacedLeverage(item_identifier="a")]


def test_validation_rejects_leverage_on_a_feature_outside_tooling():
    items = [tooling_feature(focus=[PHD])]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [MisplacedLeverage(item_identifier="a")]


def test_a_rejected_classification_is_reported_with_the_other_problems():
    items = [manifest_item("a", kind="chore")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(focus=["hobby"], items=items)).validate()
    assert len(error.value.problems) == 2


# %% how a plan reads its classification


def test_an_item_without_a_focus_serves_its_plans():
    focus = [STARTUP, TOOLING]
    plan = Plan.from_mapping(minimal_plan(focus=focus))
    assert plan.items[0].focus == [STARTUP, TOOLING]


def test_an_item_focus_replaces_its_plans():
    items = [manifest_item("a", focus=[SIDE])]
    plan = Plan.from_mapping(minimal_plan(focus=[PHD], items=items))
    assert plan.items[0].focus == [SIDE]


def test_an_item_and_plan_without_focus_serve_none():
    plan = Plan.from_mapping(minimal_plan())
    assert plan.items[0].focus == []


def test_an_item_reads_its_kind_and_leverage():
    plan = Plan.from_mapping(minimal_plan(items=[tooling_feature()]))
    item = plan.items[0]
    assert (item.kind, item.leverage) == (ItemKind.FEATURE, Leverage.HIGH)


def test_an_item_without_a_kind_has_none():
    assert Plan.from_mapping(minimal_plan()).items[0].kind is None
