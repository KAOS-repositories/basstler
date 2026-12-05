"""
The plans several suites share, with their items picked out by the part each one plays
rather than by a retyped id.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from basstler.plan.model import ItemStatus, PlanItem, PlanManifest

from .constants.paths import DatasetLocation

# %% the plan with landed items


@dataclass(frozen=True)
class LandedItemsPlan:
    """
    :attr:`DatasetLocation.PLAN_WITH_LANDED_ITEMS`, read.
    """

    manifest: PlanManifest
    """
    The plan as the dataset holds it.
    """

    @classmethod
    def read(cls) -> LandedItemsPlan:
        """
        :return: The plan, read from the dataset.
        """
        return cls(PlanManifest.from_file(DatasetLocation.PLAN_WITH_LANDED_ITEMS))

    def item_with_status(self, status: ItemStatus) -> PlanItem:
        """
        :param status: The status of the item to return: done for the landed item, in
            progress for the one depending on it, not started for the one depending on
            both.
        :return: That item.
        """
        (item,) = [item for item in self.manifest.items if item.status is status]
        return item


# %% the plan whose items are described


class InfoPlanItemId(StrEnum):
    """
    The items of :attr:`DatasetLocation.INFO_PLAN`, by the part each plays in it.
    """

    FINISHED = "finished"
    """
    Done; the described item and the leaf build on it.
    """

    DESCRIBED = "a"
    """
    In progress, with a two-paragraph problem; the first of a chain of three, and named
    by an item of :attr:`FixturePlanId.OTHER`.
    """

    WAITING = "b"
    """
    Depends on :attr:`DESCRIBED`.
    """

    LAST = "c"
    """
    Depends on :attr:`WAITING`, in the plan's second wave, with no problem recorded.
    """

    LEAF = "leaf"
    """
    Depends only on :attr:`FINISHED`, and nothing depends on it.
    """
