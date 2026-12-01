"""
What kind of work a plan item is and which of the owner's areas it serves.
"""

from __future__ import annotations

from enum import StrEnum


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


class Focus(StrEnum):
    """
    The area of the owner's work a plan or item serves; one plan can serve several.
    """

    PHD = "phd"
    """
    The doctoral research: EQL, KRROOD and robotics work.
    """

    TOOLING = "tooling"
    """
    The tools the owner works with, such as basstler.
    """

    STARTUP = "startup"
    """
    The owner's startup, such as Chaos and Bachelor Hub.
    """

    SIDE = "side"
    """
    Everything else.
    """

    @classmethod
    def from_manifest(cls, entries: list[str] | None) -> list[Focus]:
        """
        :param entries: A validated ``focus`` value, or ``None`` when the key is absent.
        :return: Each entry as a member, empty when there are none.
        """
        return [cls(entry) for entry in entries or []]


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
