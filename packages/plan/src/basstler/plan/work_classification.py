"""
What kind of work a plan item is and which of the owner's areas it serves.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from basstler.class_property import classproperty
from basstler.plan.model import ManifestKey
from basstler.playbook.component import PlaybookComponent


class ItemKind(StrEnum):
    """
    What a plan item does to the code.
    """

    BUG = "bug"
    """
    Fixes behaviour that is wrong.
    """

    MAINTENANCE = "maintenance"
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

    @classproperty
    def defaults(cls) -> tuple[FocusArea, ...]:
        """
        The areas basstler itself offers, which a validation names when no playbook is
        loaded.
        """
        return (
            cls("phd", "The doctoral research: EQL, KRROOD and robotics."),
            cls(
                "tooling",
                "The tools the owner works with, such as basstler.",
                carries_leverage=True,
            ),
            cls("startup", "The owner's startup, such as Chaos and Bachelor Hub."),
            cls("side", "Everything else."),
        )


class Leverage(StrEnum):
    """
    How much a tooling feature speeds up the owner's PhD work.
    """

    HIGH = "high"
    """
    Speeds it up noticeably.
    """

    MEDIUM = "medium"
    """
    Speeds it up somewhat.
    """

    LOW = "low"
    """
    Speeds it up little.
    """


@dataclass(frozen=True)
class NewItemRequirement(PlaybookComponent):
    """
    A key every item a save adds to a plan must carry; a playbook without it leaves the
    key optional.
    """

    key: ManifestKey
    """
    The key the new item must set.
    """

    @classproperty
    def defaults(cls) -> tuple[NewItemRequirement, ...]:
        """
        The requirements basstler itself makes of a new item beyond its model.
        """
        return (cls(ManifestKey.KIND),)
