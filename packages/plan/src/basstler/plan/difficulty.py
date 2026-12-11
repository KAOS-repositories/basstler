"""
How hard a plan item is to carry out.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from krrood.patterns.mixin import ParameterMixin

from basstler.plan.model_alias import ModelAlias

# %% difficulty


class ItemDifficulty(StrEnum):
    """
    How hard a plan item is to carry out, from easiest to hardest.
    """

    MECHANICAL = "mechanical"
    """
    Well-specified edits that follow a pattern already in the code.
    """

    ROUTINE = "routine"
    """
    An ordinary feature or fix whose design the item's notes settle.
    """

    INTRICATE = "intricate"
    """
    A settled design that is hard to carry out: it spans several modules or many cases
    that interact.
    """

    DESIGN = "design"
    """
    The item must decide how something is built.
    """

    OPEN_ENDED = "open-ended"
    """
    The item must first find out what to build.
    """

    @classmethod
    def from_recommended_model(cls, recommended_model: ModelAlias) -> ItemDifficulty:
        """
        :param recommended_model: The model an item recorded before items recorded a
            difficulty.
        :return: The difficulty that model was recommended for.
        """
        return DIFFICULTY_BY_RECOMMENDED_MODEL[recommended_model]


DIFFICULTY_BY_RECOMMENDED_MODEL: Mapping[ModelAlias, ItemDifficulty] = MappingProxyType(
    {
        ModelAlias.HAIKU: ItemDifficulty.MECHANICAL,
        ModelAlias.SONNET: ItemDifficulty.ROUTINE,
        ModelAlias.OPUS: ItemDifficulty.DESIGN,
        ModelAlias.FABLE: ItemDifficulty.OPEN_ENDED,
    }
)
"""
The difficulty each model stood for while an item recorded a model instead of a
difficulty.
"""


# %% what records a difficulty


@dataclass(eq=False, repr=False, kw_only=True)
class HasDifficulty(ParameterMixin):
    """
    Something that says how hard one plan item is.
    """

    difficulty: ItemDifficulty | None = None
    """
    How hard the item is to carry out, ``None`` when it says nothing about it.
    """
