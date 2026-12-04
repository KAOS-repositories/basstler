"""
The fixtures the review-comment tests share.
"""

from __future__ import annotations

from pathlib import PurePosixPath

import pytest

from basstler.git.commands import GitCommandRunner
from basstler.personal_notes.branch import PersonalNotesBranch, PersonalNotesLocation
from basstler.review_comments.notes import ReviewCommentNotes

from basstler_testing.scratch_repository import ScratchRepository
from basstler_testing.upstream_reviews.recorded_rest_pull_request import UPSTREAM

# %% the notes the comments are kept in


@pytest.fixture
def notes_branch(scratch_repository: ScratchRepository) -> PersonalNotesBranch:
    """
    The personal-notes branch of a scratch clone, published on its notes remote.
    """
    scratch_repository.write("README.md", "scratch repo\n")
    scratch_repository.commit_everything("initial commit")
    scratch_repository.publish_notes_branch(
        {PurePosixPath(".claude/personal/notes.md"): "- a rule\n"}
    )
    scratch_repository.resolve_notes_remote_to()
    return PersonalNotesBranch(
        PersonalNotesLocation.resolve(scratch_repository.project_root, {}),
        GitCommandRunner(scratch_repository.project_root),
    )


@pytest.fixture
def notes(notes_branch: PersonalNotesBranch) -> ReviewCommentNotes:
    """
    The recorded upstream's review comments, kept on :func:`notes_branch`.
    """
    return ReviewCommentNotes(UPSTREAM, notes_branch)
