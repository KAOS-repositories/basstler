"""
The scales that turn a plan item's difficulty into the model and effort to work it with,
and the setting that picks a person's scale.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Self

from basstler.plan.difficulty import ItemDifficulty
from basstler.plan.model_alias import ModelAlias
from basstler.plan.notes_document import NotesDocument

# %% model choices


class EffortLevel(StrEnum):
    """
    A reasoning effort Claude Code runs a model at, from least to most.
    """

    LOW = "low"
    """
    The least reasoning.
    """

    MEDIUM = "medium"
    """
    More reasoning than :attr:`LOW`.
    """

    HIGH = "high"
    """
    More reasoning than :attr:`MEDIUM`.
    """

    EXTRA_HIGH = "xhigh"
    """
    More reasoning than :attr:`HIGH`, at a higher token spend.
    """

    MAXIMUM = "max"
    """
    The most reasoning a model offers.
    """


@dataclass(frozen=True)
class ModelChoice:
    """
    A model together with the effort it runs at.
    """

    model: ModelAlias
    """
    The model.
    """

    effort: EffortLevel
    """
    The effort the model runs at.
    """

    @property
    def label(self) -> str:
        """
        The choice as a model picker shows it.
        """
        return f"{self.model.label} · {self.effort}"


# %% scales


class ModelScale(StrEnum):
    """
    A scale of model choices, one per :class:`ItemDifficulty`, by the name a setting picks
    it by.
    """

    choices: Mapping[ItemDifficulty, ModelChoice]
    """
    The choice the scale makes for an item of each difficulty.
    """

    def __new__(cls, name: str, choices: dict[ItemDifficulty, ModelChoice]) -> Self:
        """
        :param name: The name a setting picks the scale by, the member's value.
        :param choices: The choice it makes for each difficulty.
        """
        member = str.__new__(cls, name)
        member._value_ = name
        member.choices = MappingProxyType(choices)
        return member

    STANDARD = (
        "standard",
        {
            ItemDifficulty.MECHANICAL: ModelChoice(
                ModelAlias.HAIKU, EffortLevel.MEDIUM
            ),
            ItemDifficulty.ROUTINE: ModelChoice(ModelAlias.SONNET, EffortLevel.MEDIUM),
            ItemDifficulty.INTRICATE: ModelChoice(ModelAlias.SONNET, EffortLevel.HIGH),
            ItemDifficulty.DESIGN: ModelChoice(ModelAlias.OPUS, EffortLevel.MEDIUM),
            ItemDifficulty.OPEN_ENDED: ModelChoice(ModelAlias.OPUS, EffortLevel.HIGH),
        },
    )
    """
    From Haiku to Opus: the scale in force until a person picks another.
    """

    MAX = (
        "max",
        {
            ItemDifficulty.MECHANICAL: ModelChoice(ModelAlias.OPUS, EffortLevel.MEDIUM),
            ItemDifficulty.ROUTINE: ModelChoice(ModelAlias.OPUS, EffortLevel.HIGH),
            ItemDifficulty.INTRICATE: ModelChoice(
                ModelAlias.OPUS, EffortLevel.EXTRA_HIGH
            ),
            ItemDifficulty.DESIGN: ModelChoice(ModelAlias.FABLE, EffortLevel.MEDIUM),
            ItemDifficulty.OPEN_ENDED: ModelChoice(ModelAlias.FABLE, EffortLevel.HIGH),
        },
    )
    """
    From Opus to Fable, for a Claude Max subscription.
    """

    @property
    def label(self) -> str:
        """
        The scale's name as a model picker shows it.
        """
        return self.value.capitalize()

    def describe(self) -> str:
        """
        :return: The scale's name, then one line per difficulty with the choice it makes.
        """
        return "\n".join(
            [
                f"{self}:",
                *(
                    f"  {difficulty}: {choice.label}"
                    for difficulty, choice in self.choices.items()
                ),
            ]
        )


# %% the personal setting


class ModelScaleSetting(NotesDocument):
    """
    The scale a person's plan items are recommended on, as their notes branch holds it.
    """

    scale: ModelScale = ModelScale.STANDARD
    """
    The scale in force; :attr:`ModelScale.STANDARD` until the person picks another.
    """
