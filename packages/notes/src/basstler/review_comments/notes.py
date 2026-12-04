"""
Keeping a repository's review comments on its personal-notes branch.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path, PurePosixPath

from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubAttemptReader
from basstler.github.repository import HasRepository
from basstler.github.repository_visibility import RepositoryVisibility
from basstler.personal_notes.access import NotesRepositoryAccess
from basstler.personal_notes.branch import (
    NotesBranchWriter,
    NotesFileChanges,
    NotesWriteOutcome,
    PersonalNotesBranch,
    PersonalNotesLocation,
)
from basstler.review_comments.exceptions import (
    CheckoutRepositoryUnknownError,
    CommentsOutsideTheirNotesError,
    PrivateCommentsInPublicNotesError,
)
from basstler.review_comments.locations import ReviewCommentLocation
from basstler.review_comments.records import CollectionMark, PullRequestReviewRecord
from basstler.shell_configuration import FetchedBranchReference


class RecordFile(StrEnum):
    """
    How a saved record is named within its directory.
    """

    SUFFIX = ".json"
    """
    The extension every record carries.
    """


# %% one write


@dataclass(frozen=True)
class ReviewCommentWrite:
    """
    One change to the review comments the notes keep, pushed as one commit.
    """

    records: tuple[PullRequestReviewRecord, ...] = ()
    """
    The pull requests whose saved threads are replaced.
    """

    collected_at: datetime | None = None
    """
    When a collection listed the updated pull requests, ``None`` for a write that is no
    collection.
    """


# %% the notes


@dataclass(frozen=True)
class ReviewCommentNotes(HasRepository):
    """
    The review comments written in :attr:`repository`, kept on its personal-notes
    branch.
    """

    branch: PersonalNotesBranch
    """
    The personal-notes branch keeping them.
    """

    push_attempts: int = 3
    """
    How many times a write is applied to the latest branch and pushed before a push
    another session's writes keep rejecting is given up on.
    """

    @classmethod
    def of_clone(
        cls,
        project_root: Path,
        environment: Mapping[str, str],
        github: GitHubAttemptReader,
    ) -> ReviewCommentNotes:
        """
        :param project_root: The clone of the repository.
        :param environment: The environment the notes settings are read from.
        :param github: Reads who can read the repository and its notes repository.
        :return: The clone's own repository's comments, on its personal-notes branch.
        :raises CheckoutRepositoryUnknownError: If the clone names no GitHub repository.
        :raises PrivateCommentsInPublicNotesError: See :meth:`for_access`.
        """
        access = NotesRepositoryAccess.of_clone(project_root, environment)
        if access is None:
            raise CheckoutRepositoryUnknownError()
        branch = PersonalNotesBranch(
            PersonalNotesLocation.resolve(project_root, environment),
            GitCommandRunner(project_root),
        )
        return cls.for_access(access, branch, github)

    @classmethod
    def for_access(
        cls,
        access: NotesRepositoryAccess,
        branch: PersonalNotesBranch,
        github: GitHubAttemptReader,
    ) -> ReviewCommentNotes:
        """
        :param access: The clone's checkout and notes repositories.
        :param branch: The clone's personal-notes branch.
        :param github: Reads who can read either repository.
        :return: The checkout repository's comments, kept on *branch*.
        :raises CheckoutRepositoryUnknownError: If the clone names no checkout
            repository.
        :raises PrivateCommentsInPublicNotesError: If the notes live in another
            repository that may be public while the checkout's may be private.
        """
        repository = access.checkout_repository
        if repository is None:
            raise CheckoutRepositoryUnknownError()
        if (
            access.notes_repository != repository
            and RepositoryVisibility.read_from(github, repository)
            is not RepositoryVisibility.PUBLIC
            and RepositoryVisibility.read_from(github, access.notes_repository)
            is not RepositoryVisibility.PRIVATE
        ):
            raise PrivateCommentsInPublicNotesError(repository, access.notes_repository)
        return cls(repository, branch)

    @staticmethod
    def record_path(number: int) -> PurePosixPath:
        """
        :param number: A pull request's number.
        :return: Where its record lives, from the branch's root.
        """
        return PurePosixPath(
            ReviewCommentLocation.PULL_REQUESTS.as_posix(), str(number)
        ).with_suffix(RecordFile.SUFFIX)

    def saved(self, number: int) -> PullRequestReviewRecord | None:
        """
        :param number: A pull request's number.
        :return: Its record on the branch as last fetched, ``None`` when it has none.
        """
        text = self.branch.git.file_at(
            FetchedBranchReference.PERSONAL_NOTES, self.record_path(number)
        )
        if text is None:
            return None
        return PullRequestReviewRecord.from_json(json.loads(text), self)

    def last_collection(self) -> datetime | None:
        """
        :return: When a session start last collected comments, as the branch last
            fetched says, ``None`` when none has.
        """
        text = self.branch.git.file_at(
            FetchedBranchReference.PERSONAL_NOTES, ReviewCommentLocation.COLLECTION
        )
        if text is None:
            return None
        return CollectionMark.from_json(json.loads(text)).collected_at

    def save(self, write: ReviewCommentWrite) -> NotesWriteOutcome:
        """
        Push *write* to the personal-notes branch.

        :param write: The records and collection time to save.
        :return: Whether anything was pushed.
        :raises CommentsOutsideTheirNotesError: If a record is of a pull request on
            another repository.
        """
        changes: dict[PurePosixPath, str | None] = {}
        for record in write.records:
            if record.pull_request.repository != self.repository:
                raise CommentsOutsideTheirNotesError(
                    record.pull_request, self.repository
                )
            changes[self.record_path(record.pull_request.number)] = self._document(
                record.to_json()
            )
        if write.collected_at is not None:
            changes[PurePosixPath(ReviewCommentLocation.COLLECTION.as_posix())] = (
                self._document(CollectionMark(write.collected_at).to_json())
            )
        numbers = ", ".join(
            f"#{record.pull_request.number}" for record in write.records
        )
        return NotesBranchWriter(self.branch, self.push_attempts).write(
            NotesFileChanges(changes),
            f"save the review comments of {numbers or 'no pull request'}",
        )

    @staticmethod
    def _document(content: dict[str, object]) -> str:
        """
        :param content: A record's saved form.
        :return: It as the text of its file.
        """
        return f"{json.dumps(content, indent=2)}\n"
