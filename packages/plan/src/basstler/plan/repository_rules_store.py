"""
A repository's rules as its personal-notes branch holds them.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from basstler.class_property import classproperty
from basstler.locations import ProjectLocation
from basstler.plan.notes_document import NotesDocumentStore
from basstler.plan.repository_rules import RepositoryRules


@dataclass(frozen=True)
class RepositoryRulesStore(NotesDocumentStore[RepositoryRules]):
    """
    Reads and writes one repository's rules on its notes branch.
    """

    @classproperty
    def document_path(cls) -> PurePosixPath:
        return PurePosixPath(ProjectLocation.PLAN_RULES)
