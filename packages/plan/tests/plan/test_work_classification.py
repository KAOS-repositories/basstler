"""
Tests for what kind of work an item is and which focus it serves: the values
``plan.yaml`` accepts, and how an item's focus follows its plan's.
"""

from __future__ import annotations

import pytest

from basstler.plan.exceptions import (
    MisplacedLeverage,
    PlanValidationError,
    UnknownManifestValue,
)
from basstler.plan.model import ManifestKey
from basstler.plan.structure import Plan
from basstler.plan.validation import PlanValidator
from basstler.plan.work_classification import Focus, ItemKind, Leverage

from basstler_testing.manifest_builders import manifest_item, minimal_plan

# %% accepted values


@pytest.mark.parametrize("kind", list(ItemKind))
def test_validation_accepts_every_item_kind(kind):
    items = [manifest_item("a", kind=kind.value)]
    PlanValidator(minimal_plan(items=items)).validate()


def test_validation_accepts_several_focuses_on_one_plan():
    focus = [Focus.STARTUP.value, Focus.TOOLING.value]
    PlanValidator(minimal_plan(focus=focus)).validate()


def test_validation_accepts_an_item_focus_overriding_its_plans():
    items = [manifest_item("a", focus=[Focus.SIDE.value])]
    PlanValidator(minimal_plan(focus=[Focus.PHD.value], items=items)).validate()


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
    items = [manifest_item("a", focus=Focus.PHD.value)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [
        UnknownManifestValue(
            key=ManifestKey.FOCUS, value=Focus.PHD.value, item_identifier="a"
        )
    ]


def test_validation_rejects_an_unknown_leverage():
    items = [
        manifest_item(
            "a",
            kind=ItemKind.FEATURE.value,
            focus=[Focus.TOOLING.value],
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
        "focus": [Focus.TOOLING.value],
        "leverage": Leverage.HIGH.value,
    }
    return manifest_item("a", **{**fields, **overrides})


def test_validation_accepts_leverage_on_a_tooling_feature():
    PlanValidator(minimal_plan(items=[tooling_feature()])).validate()


def test_validation_accepts_leverage_on_a_feature_whose_plan_is_tooling_and_startup():
    items = [
        manifest_item("a", kind=ItemKind.FEATURE.value, leverage=Leverage.LOW.value)
    ]
    focus = [Focus.STARTUP.value, Focus.TOOLING.value]
    PlanValidator(minimal_plan(focus=focus, items=items)).validate()


def test_validation_rejects_leverage_on_a_bug():
    items = [tooling_feature(kind=ItemKind.BUG.value)]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [MisplacedLeverage(item_identifier="a")]


def test_validation_rejects_leverage_on_a_feature_outside_tooling():
    items = [tooling_feature(focus=[Focus.PHD.value])]
    problems = PlanValidator(minimal_plan(items=items)).problems
    assert problems == [MisplacedLeverage(item_identifier="a")]


def test_a_rejected_classification_is_reported_with_the_other_problems():
    items = [manifest_item("a", kind="chore")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(focus=["hobby"], items=items)).validate()
    assert len(error.value.problems) == 2


# %% how a plan reads its classification


def test_an_item_without_a_focus_serves_its_plans():
    focus = [Focus.STARTUP.value, Focus.TOOLING.value]
    plan = Plan.from_mapping(minimal_plan(focus=focus))
    assert plan.items[0].focus == [Focus.STARTUP, Focus.TOOLING]


def test_an_item_focus_replaces_its_plans():
    items = [manifest_item("a", focus=[Focus.SIDE.value])]
    plan = Plan.from_mapping(minimal_plan(focus=[Focus.PHD.value], items=items))
    assert plan.items[0].focus == [Focus.SIDE]


def test_an_item_and_plan_without_focus_serve_none():
    plan = Plan.from_mapping(minimal_plan())
    assert plan.items[0].focus == []


def test_an_item_reads_its_kind_and_leverage():
    plan = Plan.from_mapping(minimal_plan(items=[tooling_feature()]))
    item = plan.items[0]
    assert (item.kind, item.leverage) == (ItemKind.FEATURE, Leverage.HIGH)


def test_an_item_without_a_kind_has_none():
    assert Plan.from_mapping(minimal_plan()).items[0].kind is None
