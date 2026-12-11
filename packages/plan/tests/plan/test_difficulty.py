"""
Tests for basstler.plan.difficulty: how hard a plan item is, and the difficulty a
recorded model stood for.
"""

from __future__ import annotations

import pytest

from basstler.plan.difficulty import ItemDifficulty
from basstler.plan.model_alias import ModelAlias

# %% the model an item used to record


@pytest.mark.parametrize(
    ("recommended_model", "difficulty"),
    [
        (ModelAlias.HAIKU, ItemDifficulty.MECHANICAL),
        (ModelAlias.SONNET, ItemDifficulty.ROUTINE),
        (ModelAlias.OPUS, ItemDifficulty.DESIGN),
    ],
)
def test_a_recorded_model_reads_as_the_difficulty_it_was_recommended_for(
    recommended_model: ModelAlias, difficulty: ItemDifficulty
):
    """
    Each of the three models items used to record maps to the level it was picked for.
    """
    assert ItemDifficulty.from_recommended_model(recommended_model) is difficulty


@pytest.mark.parametrize("recommended_model", list(ModelAlias))
def test_every_model_reads_as_a_difficulty(recommended_model: ModelAlias):
    """
    No alias an old item may hold is left without a difficulty.
    """
    assert ItemDifficulty.from_recommended_model(recommended_model) in list(
        ItemDifficulty
    )
