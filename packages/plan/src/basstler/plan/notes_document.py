"""
YAML documents the personal-notes branch holds, and the store that reads and writes one.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Self

import yaml

from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.github.repository_resources import TypeBinding
from basstler.json_model import ValidatedJSONModel
from basstler.personal_notes.branch import (
    NotesBranchWriter,
    NotesFileChanges,
    NotesWriteOutcome,
    PersonalNotesBranch,
    PersonalNotesLocation,
)
from basstler.shell_configuration import FetchedBranchReference
from basstler.text_file import TextFile

# %% the document


class NotesDocument(ValidatedJSONModel):
    """
    A YAML document of the notes branch, which reads as its defaults where there is no
    file.
    """

    @classmethod
    def from_yaml(cls, text: str) -> Self:
        """
        :param text: The document's YAML; empty when there is no file.
        :raises pydantic.ValidationError: If the YAML does not hold a valid document.
        :return: The document it holds.
        """
        return cls.from_json(yaml.safe_load(text) or {})

    @classmethod
    def from_file(cls, path: Path) -> Self:
        """
        :param path: Where the document's file is, or would be.
        :raises pydantic.ValidationError: If the file does not hold a valid document.
        :return: The document it holds; its defaults if there is no such file.
        """
        return cls.from_yaml(TextFile(path).read() if path.exists() else "")

    def render(self) -> str:
        """
        :return: The document's YAML.
        """
        return yaml.safe_dump(
            self.to_json(),
            sort_keys=False,
            allow_unicode=True,
            width=92,
        )


# %% the store


@dataclass(frozen=True)
class NotesDocumentStore[DocumentType: NotesDocument](TypeBinding, ABC):
    """
    Reads and writes one document on a notes branch, bound to the document's model.
    """

    branch: PersonalNotesBranch
    """
    The notes branch holding the document.
    """

    @classproperty
    @abstractmethod
    def document_path(cls) -> PurePosixPath:
        """
        The document's path, relative to the notes branch's root.
        """

    @classproperty
    def document_type(cls) -> type[DocumentType]:
        """
        The model this store's document parses into.
        """
        return cls.bound_type_argument(NotesDocumentStore)

    @classmethod
    def from_project_root(cls, project_root: Path) -> Self:
        """
        :param project_root: The clone whose settings say where the notes are.
        :return: The store over that clone's notes branch.
        """
        return cls(
            PersonalNotesBranch(
                location=PersonalNotesLocation.resolve(project_root, os.environ),
                git=GitCommandRunner(project_root),
            )
        )

    def read_fetched(self) -> DocumentType:
        """
        :return: The document on the notes branch as last fetched; its defaults if the
            branch holds no such file.
        """
        file = FetchedBranchReference.PERSONAL_NOTES.file_at(self.document_path)
        if not self.branch.git.attempt("cat-file", "-e", file).succeeded:
            return self.document_type()
        return self.document_type.from_yaml(self.branch.git.run("show", file))

    def read(self) -> DocumentType:
        """
        Fetch the notes branch, then read its document.

        :raises NotesBranchMissingError: If no remote has the notes branch.
        :return: The latest document.
        """
        self.branch.fetch()
        return self.read_fetched()

    def write(self, document: DocumentType, message: str) -> NotesWriteOutcome:
        """
        Replace the document on the notes branch and push it.

        :param document: The document the branch is to hold.
        :param message: The commit message.
        :return: Whether anything was pushed.
        """
        return NotesBranchWriter(self.branch).write(
            NotesFileChanges({self.document_path: document.render()}), message
        )
