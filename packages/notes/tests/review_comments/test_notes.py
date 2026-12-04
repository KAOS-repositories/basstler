"""
Tests for review_comments/notes.py: keeping review comments on the personal-notes branch
of the repository they were written in.
"""

from __future__ import annotations

from datetime import UTC, datetime
import pytest

from basstler.github.repository import PullRequestReference, Repository
from basstler.personal_notes.access import NotesRepositoryAccess
from basstler.review_comments.exceptions import (
    CommentsOutsideTheirNotesError,
    PrivateCommentsInPublicNotesError,
)
from basstler.review_comments.notes import ReviewCommentNotes, ReviewCommentWrite
from basstler.review_comments.records import PullRequestReviewRecord

from basstler_testing.github.visibility_client import visibility_client
from basstler_testing.upstream_reviews.recorded_rest_pull_request import (
    NUMBER,
    PULL_REQUEST,
    UPSTREAM,
    make_reader,
    pull_request_responses,
)

READ_AT = datetime(2026, 8, 6, 12, tzinfo=UTC)
"""
When the recorded pull request is taken to have been read.
"""

PUBLIC_NOTES = Repository("an-owner", "public-notes")
"""
A public repository keeping the notes of another.
"""

PRIVATE_NOTES = Repository("an-owner", "private-notes")
"""
A private repository keeping the notes of another.
"""


@pytest.fixture
def record() -> PullRequestReviewRecord:
    """
    The recorded pull request's review threads, read at :data:`READ_AT`.
    """
    return PullRequestReviewRecord.from_threads(
        PULL_REQUEST,
        make_reader(pull_request_responses()).read_review_threads(NUMBER),
        READ_AT,
    )


# %% saving and reading back


def test_a_saved_record_reads_back_from_the_notes(notes, record):
    """
    A record pushed to the notes branch is read back once fetched.
    """
    notes.save(ReviewCommentWrite(records=(record,)))
    notes.branch.fetch()

    assert notes.saved(record.pull_request.number) == record


def test_saving_a_pull_request_again_replaces_its_record(notes, record):
    """
    Reading a pull request again keeps one record of it, holding each thread once.
    """
    read_again = PullRequestReviewRecord(
        pull_request=record.pull_request,
        read_at=datetime(2026, 8, 6, 13, tzinfo=UTC),
        threads=record.threads,
    )

    notes.save(ReviewCommentWrite(records=(record,)))
    notes.save(ReviewCommentWrite(records=(read_again,)))
    notes.branch.fetch()

    assert notes.saved(record.pull_request.number) == read_again


def test_a_pull_request_never_saved_has_no_record(notes, record):
    """
    Only the pull requests saved have a record.
    """
    notes.save(ReviewCommentWrite(records=(record,)))
    notes.branch.fetch()

    assert notes.saved(record.pull_request.number + 1) is None


def test_the_last_collection_reads_back_from_the_notes(notes):
    """
    A collection's time pushed to the notes branch is read back once fetched.
    """
    notes.save(ReviewCommentWrite(collected_at=READ_AT))
    notes.branch.fetch()

    assert notes.last_collection() == READ_AT


def test_notes_never_collected_have_no_last_collection(notes):
    """
    Notes no session start collected into name no last collection.
    """
    notes.branch.fetch()

    assert notes.last_collection() is None


# %% the notes of the repository the comments were written in


def test_comments_of_another_repository_are_refused(notes, record):
    """
    A repository's notes keep only the comments written in it.
    """
    other = Repository("another-owner", "another-repository")
    foreign = PullRequestReviewRecord(
        pull_request=PullRequestReference(other, NUMBER),
        read_at=record.read_at,
        threads=record.threads,
    )

    with pytest.raises(CommentsOutsideTheirNotesError):
        notes.save(ReviewCommentWrite(records=(foreign,)))


@pytest.mark.parametrize(
    ("public", "private", "notes_repository"),
    [
        pytest.param([UPSTREAM], [], UPSTREAM, id="own notes of a public repository"),
        pytest.param([], [UPSTREAM], UPSTREAM, id="own notes of a private repository"),
        pytest.param([UPSTREAM], [], PUBLIC_NOTES, id="public into public notes"),
        pytest.param([UPSTREAM], [], PRIVATE_NOTES, id="public into private notes"),
        pytest.param(
            [],
            [UPSTREAM, PRIVATE_NOTES],
            PRIVATE_NOTES,
            id="private into private notes",
        ),
    ],
)
def test_notes_the_comments_may_reach_are_their_repository_s(
    notes_branch, public, private, notes_repository
):
    """
    Comments reach the repository's own notes, and any notes of a public one.
    """
    github = visibility_client(public=[*public, PUBLIC_NOTES], private=private)
    access = NotesRepositoryAccess(notes_repository, UPSTREAM)

    assert ReviewCommentNotes.for_access(access, notes_branch, github) == (
        ReviewCommentNotes(UPSTREAM, notes_branch)
    )


@pytest.mark.parametrize(
    ("private", "notes_repository"),
    [
        pytest.param([UPSTREAM], PUBLIC_NOTES, id="private into public notes"),
        pytest.param([], PUBLIC_NOTES, id="unreadable into public notes"),
        pytest.param([UPSTREAM], PRIVATE_NOTES, id="private into unreadable notes"),
    ],
)
def test_comments_that_may_be_private_never_reach_notes_that_may_be_public(
    notes_branch, private, notes_repository
):
    """
    Visibility GitHub does not report counts against saving.
    """
    github = visibility_client(public=[PUBLIC_NOTES], private=private)
    access = NotesRepositoryAccess(notes_repository, UPSTREAM)

    with pytest.raises(PrivateCommentsInPublicNotesError):
        ReviewCommentNotes.for_access(access, notes_branch, github)
