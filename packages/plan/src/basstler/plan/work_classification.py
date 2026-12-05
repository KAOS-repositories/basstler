"""
What kind of work a plan item is and which areas of work it serves.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass
from enum import StrEnum

from basstler.class_name import HyphenatedClassName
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
class FocusArea(HyphenatedClassName, PlaybookComponent, ABC):
    """
    An area of work a plan or item can serve, each a subclass a playbook declares, named
    after the area followed by ``Area``.

    basstler declares none: the areas are the playbook owner's own.
    """

    @classproperty
    def area_name(cls) -> str:
        """
        The name ``plan.yaml``'s ``focus`` gives the area: its class name before
        ``Area``, in lower case and joined by hyphens.
        """
        return cls.hyphenated_class_name("Area")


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
        return (cls(ManifestKey.KIND), cls(ManifestKey.PROBLEM))
