"""
What kind of work a plan item is and which areas of work it serves.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

from basstler.class_property import classproperty
from basstler.plan.model import ManifestKey
from basstler.playbook.component import PlaybookComponent

# %% item kind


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


# %% focus areas


@dataclass(frozen=True)
class FocusArea(PlaybookComponent, ABC):
    """
    An area of work a plan or item can serve, each a subclass a playbook declares.

    basstler declares none: the areas are the playbook owner's own.
    """

    @classproperty
    @abstractmethod
    def spelling(cls) -> str:
        """
        The spelling ``plan.yaml``'s ``focus`` uses for the area.
        """


# %% new item requirements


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
