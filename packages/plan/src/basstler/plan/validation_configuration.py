"""
What a playbook configures about a plan's validation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from basstler.plan.work_classification import FocusArea, NewItemRequirement
from basstler.playbook.personal_playbook import CheckoutPlaybook
from basstler.playbook.playbook import Playbook

# %% playbook configuration


@dataclass(frozen=True)
class ValidationConfiguration:
    """
    What a playbook configures about a plan's validation.
    """

    focus_areas: tuple[FocusArea, ...] = ()
    """
    The areas a ``focus`` may name.
    """

    new_item_requirements: tuple[NewItemRequirement, ...] = field(
        default_factory=lambda: NewItemRequirement.defaults
    )
    """
    The keys a new item must set.
    """

    def accepts_focus(self, area_name: Any) -> bool:
        """
        :param area_name: One entry of a ``focus``.
        :return: Whether it names one of :attr:`focus_areas`.
        """
        return area_name in {area.area_name for area in self.focus_areas}

    @classmethod
    def from_playbook(cls, playbook: Playbook) -> ValidationConfiguration:
        """
        :param playbook: The playbook a project runs basstler with.
        :return: The configuration its components give.
        """
        return cls(
            playbook.components_of(FocusArea),
            playbook.components_of(NewItemRequirement),
        )

    @classmethod
    def from_project(cls, project_root: Path) -> ValidationConfiguration:
        """
        :param project_root: The root of a project.
        :return: The configuration of the playbook the checkout runs, or the default
            one when it declares none, which loads no distribution.
        """
        checkout_playbook = CheckoutPlaybook(project_root)
        if checkout_playbook.runs_default_playbook:
            return cls()
        return cls.from_playbook(checkout_playbook.read())
