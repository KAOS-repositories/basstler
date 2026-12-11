"""
The plans of :attr:`DatasetLocation.DEFERRED_DEPENDENCY_PLANS`, whose items depend on
deferred items within their own plan and across the two plans.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from basstler.plan.dependencies import ItemReference, PlanDirectory
from basstler.plan.model import PlanDocument
from basstler.plan.structure import Plan

from ..constants.paths import DatasetLocation

# %% the plans and their items


class DeferringPlanItem(StrEnum):
    """
    The items of :attr:`DeferredDependencyPlan.DEFERRING`.
    """

    GROUNDWORK = "groundwork"
    """
    What :attr:`PARKED` builds on.
    """

    PARKED = "parked"
    """
    The deferred item, depending on :attr:`GROUNDWORK` and on
    :attr:`WaitingPlanItem.SHARED_BASE`.
    """

    WAITING_HERE = "waiting-here"
    """
    Depends on :attr:`PARKED`.
    """

    WAITING_ON_ELSEWHERE = "waiting-on-elsewhere"
    """
    Depends on :attr:`WaitingPlanItem.ELSEWHERE_PARKED`.
    """

    UNAFFECTED = "unaffected"
    """
    Depends on :attr:`GROUNDWORK` alone.
    """


class WaitingPlanItem(StrEnum):
    """
    The items of :attr:`DeferredDependencyPlan.WAITING`.
    """

    SHARED_BASE = "shared-base"
    """
    What :attr:`DeferringPlanItem.PARKED` builds on.
    """

    WAITING_THERE = "waiting-there"
    """
    Depends on :attr:`DeferringPlanItem.PARKED`.
    """

    ELSEWHERE_PARKED = "elsewhere-parked"
    """
    A deferred item depending on nothing.
    """


class DeferredDependencyPlan(StrEnum):
    """
    The ids of the plans the directory holds.
    """

    DEFERRING = "deferring-plan"
    """
    The plan holding :class:`DeferringPlanItem`.
    """

    WAITING = "waiting-plan"
    """
    The plan holding :class:`WaitingPlanItem`.
    """

    def reference(self, item_identifier: str) -> ItemReference:
        """
        :param item_identifier: An item of this plan.
        :return: That item, as ``<plan-id>/<item-id>``.
        """
        return ItemReference(item_identifier=item_identifier, plan_id=self.value)

    @property
    def plan(self) -> Plan:
        """
        This plan, as its manifest declares it.
        """
        return deferred_dependency_plan_directory().plan(self.value)

    @property
    def manifest(self) -> Path:
        """
        Where this plan's manifest is.
        """
        return (
            DatasetLocation.DEFERRED_DEPENDENCY_PLANS
            / self.value
            / PlanDocument.MANIFEST
        )


def deferred_dependency_plan_directory() -> PlanDirectory:
    """
    :return: A fresh reading of :attr:`DatasetLocation.DEFERRED_DEPENDENCY_PLANS`.
    """
    return PlanDirectory(DatasetLocation.DEFERRED_DEPENDENCY_PLANS)
