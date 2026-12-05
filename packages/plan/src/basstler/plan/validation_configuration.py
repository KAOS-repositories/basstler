"""
What a playbook configures about a plan's validation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from basstler.plan.work_classification import NewItemRequirement
from basstler.playbook.playbook import Playbook, PlaybookFile

# %% playbook configuration


@dataclass(frozen=True)
class ValidationConfiguration:
    """
    What a playbook configures about a plan's validation.
    """

    new_item_requirements: tuple[NewItemRequirement, ...] = field(
        default_factory=lambda: NewItemRequirement.defaults
    )
    """
    The keys a new item must set.
    """

    @classmethod
    def from_playbook(cls, playbook: Playbook) -> ValidationConfiguration:
        """
        :param playbook: The playbook a project runs basstler with.
        :return: The configuration its components give.
        """
        return cls(playbook.components_of(NewItemRequirement))

    @classmethod
    def from_project(cls, project_root: Path) -> ValidationConfiguration:
        """
        :param project_root: The root of a project.
        :return: The configuration of the playbook the project declares, or the
            default one when it declares none, which loads no distribution.
        """
        playbook_file = PlaybookFile(project_root)
        if not playbook_file.path.is_file():
            return cls()
        return cls.from_playbook(playbook_file.read())
