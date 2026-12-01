"""
What kind of work a plan item is and which of the owner's areas it serves.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from basstler.playbook.component import PlaybookComponent
from basstler.playbook.playbook import DefaultPlaybook


class ItemKind(StrEnum):
    """
    What a plan item does to the code.
    """

    BUG = "bug"
    """
    Fixes behaviour that is wrong.
    """

    CLEANUP = "cleanup"
    """
    Improves the code or removes duplication without changing behaviour.
    """

    FEATURE = "feature"
    """
    Adds a capability.
    """


@dataclass(frozen=True)
class FocusArea(PlaybookComponent):
    """
    An area of the owner's work that a plan or item can serve; one plan can serve several.
    """

    name: str
    """
    The spelling ``plan.yaml``'s ``focus`` uses.
    """

    description: str
    """
    What work the area covers.
    """

    carries_leverage: bool = False
    """
    Whether a feature serving this area records its :class:`Leverage`.
    """

    @classmethod
    def installed_names(cls) -> tuple[str, ...]:
        """
        :return: The name of each area in the default playbook, in its order.
        """
        return tuple(area.name for area in cls.installed())

    @classmethod
    def installed(cls) -> tuple[FocusArea, ...]:
        """
        :return: The areas of the default playbook, in its order.
        """
        return DefaultPlaybook().components_of(cls)


class Leverage(StrEnum):
    """
    How much a tooling feature speeds up the owner's PhD work.
    """

    HIGH = "high"
    """
    Speeds it up noticeably.
    """

    LOW = "low"
    """
    Speeds it up little.
    """
