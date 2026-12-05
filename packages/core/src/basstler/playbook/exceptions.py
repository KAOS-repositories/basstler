"""
The errors a playbook raises when it is built or read wrongly.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from krrood.exceptions import DataclassException

from basstler.playbook.commands import PlaybookCommand
from basstler.playbook.component import PlaybookComponent


@dataclass
class ComponentNotInPlaybook(DataclassException, LookupError):
    """
    Raised when a component to leave out of a playbook is not in it.
    """

    component: PlaybookComponent
    """
    The component that was not found.
    """

    def error_message(self) -> str:
        return f"the playbook holds no {self.component!r}, so it cannot be left out"

    def suggest_correction(self) -> str:
        return (
            "Leave out only components the playbook holds; list them with "
            "Playbook.components."
        )


@dataclass
class PlaybookNotDeclared(DataclassException, LookupError):
    """
    Raised when a project's playbook module does not declare its playbook.
    """

    path: Path
    """
    The module that was read.
    """

    variable: str
    """
    The module-level name the playbook is read from.
    """

    def error_message(self) -> str:
        return f"{self.path} declares no Playbook named {self.variable}"

    def suggest_correction(self) -> str:
        return (
            f"Assign the project's playbook to {self.variable} in {self.path}, for "
            f"example {self.variable} = DefaultPlaybook(), or delete the file to use "
            "the default playbook."
        )


@dataclass
class PersonalPlaybookNotFetched(DataclassException, LookupError):
    """
    Raised when a personal playbook to approve is not the one the clone fetched.
    """

    blob_id: str
    """
    The git blob id given for approval.
    """

    fetched_blob_id: str | None
    """
    The git blob id of the fetched personal playbook, ``None`` when none was fetched.
    """

    def error_message(self) -> str:
        if self.fetched_blob_id is None:
            return (
                f"{self.blob_id} cannot be approved: the fetched personal-notes branch "
                "holds no personal playbook"
            )
        return (
            f"{self.blob_id} cannot be approved: the fetched personal playbook is "
            f"{self.fetched_blob_id}"
        )

    def suggest_correction(self) -> str:
        return (
            f"Run {PlaybookCommand.SHOW_PERSONAL.invocation}, read the source it prints "
            "and approve the blob id it prints with it."
        )
