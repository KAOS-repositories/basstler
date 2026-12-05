"""
Tests for basstler.plan.model_scale: the model and effort each scale chooses for a
difficulty, and the setting that picks a person's scale.
"""

from __future__ import annotations

from pathlib import Path

import pydantic
import pytest

from basstler.plan.difficulty import ItemDifficulty
from basstler.plan.model_alias import ModelAlias
from basstler.plan.model_scale import (
    EffortLevel,
    ModelChoice,
    ModelScale,
    ModelScaleSetting,
)

# %% scales


@pytest.mark.parametrize("scale", list(ModelScale))
def test_a_scale_chooses_for_every_difficulty(scale: ModelScale):
    """
    A scale leaves no difficulty without a model, in the order of the levels.
    """
    assert list(scale.choices) == list(ItemDifficulty)


def test_the_max_scale_starts_at_opus_and_ends_at_fable():
    """
    The scale for a Claude Max subscription, level by level.
    """
    choices = ModelScale.MAX.choices

    assert (
        choices[ItemDifficulty.MECHANICAL],
        choices[ItemDifficulty.ROUTINE],
        choices[ItemDifficulty.INTRICATE],
        choices[ItemDifficulty.DESIGN],
        choices[ItemDifficulty.OPEN_ENDED],
    ) == (
        ModelChoice(ModelAlias.OPUS, EffortLevel.MEDIUM),
        ModelChoice(ModelAlias.OPUS, EffortLevel.HIGH),
        ModelChoice(ModelAlias.OPUS, EffortLevel.EXTRA_HIGH),
        ModelChoice(ModelAlias.FABLE, EffortLevel.MEDIUM),
        ModelChoice(ModelAlias.FABLE, EffortLevel.HIGH),
    )


def test_a_choice_is_labelled_by_its_model_and_its_effort():
    """
    The label a picker shows names both halves of the choice.
    """
    choice = ModelChoice(ModelAlias.OPUS, EffortLevel.EXTRA_HIGH)

    assert choice.label == f"{ModelAlias.OPUS.label} · {EffortLevel.EXTRA_HIGH}"


@pytest.mark.parametrize("scale", list(ModelScale))
def test_a_scale_describes_itself_by_its_name_and_its_choice_for_each_difficulty(
    scale: ModelScale,
):
    """
    What ``basstler model-scale show`` prints for a scale.
    """
    assert scale.describe().splitlines() == [
        f"{scale}:",
        *(
            f"  {difficulty}: {choice.label}"
            for difficulty, choice in scale.choices.items()
        ),
    ]


# %% the personal setting


def test_no_setting_is_the_standard_scale():
    """
    A person who picked no scale is on the standard one.
    """
    assert ModelScaleSetting.from_yaml("") == ModelScaleSetting(ModelScale.STANDARD)


@pytest.mark.parametrize("scale", list(ModelScale))
def test_a_setting_reads_back_what_it_renders(scale: ModelScale):
    """
    The file a setting writes is one it reads.
    """
    setting = ModelScaleSetting(scale)

    assert ModelScaleSetting.from_yaml(setting.render()) == setting


def test_a_setting_naming_no_shipped_scale_is_refused():
    """
    A scale basstler does not ship is an error, not a fallback to the default.
    """
    rendered = ModelScaleSetting(ModelScale.MAX).render()

    with pytest.raises(pydantic.ValidationError):
        ModelScaleSetting.from_yaml(rendered.replace(ModelScale.MAX, "unlimited"))


def test_a_missing_setting_file_is_the_default_setting(tmp_path: Path):
    """
    The plan site builds for an owner who never picked a scale.
    """
    assert ModelScaleSetting.from_file(tmp_path / "absent.yaml") == ModelScaleSetting()
