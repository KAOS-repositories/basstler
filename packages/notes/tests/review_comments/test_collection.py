"""
Tests for review_comments/collection.py: saving at session start the review comments of
the pull requests updated since the last collection that no resolve read.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from basstler.git.commands import GitCommandRunner
from basstler.github.issue import IssueListing, IssueState
from basstler.github.repository import PullRequestReference
from basstler.personal_notes.branch import PersonalNotesBranch, PersonalNotesLocation
from basstler.review_comments.collection import ReviewCommentCollection
from basstler.review_comments.notes import ReviewCommentNotes, ReviewCommentWrite
from basstler.review_comments.records import PullRequestReviewRecord
from basstler.text_file import TextFile

from basstler_testing.constants.notes import ScratchBranch
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.recorded_client import RecordedGitHubClient
from basstler_testing.scratch_repository import ScratchRepository
from basstler_testing.upstream_reviews.recorded_rest_pull_request import (
    NUMBER,
    PULL_REQUEST,
    UPSTREAM,
    make_reader,
    pull_request_responses,
)

LAST_COLLECTION = datetime(2026, 8, 6, 10, tzinfo=UTC)
"""
When the recorded upstream's comments were last collected.
"""

NOW = datetime(2026, 8, 6, 12, tzinfo=UTC)
"""
When the collection under test runs.
"""

RESOLVED_NUMBER = 512
"""
The recorded pull request a resolve read after its last update.
"""

RESOLVED_AT = datetime(2026, 8, 6, 10, 45, tzinfo=UTC)
"""
When that resolve read it, after its update at half past ten.
"""


def notes_commit_count(repository: ScratchRepository) -> int:
    """
    :param repository: The scratch clone whose notes remote to count.
    :return: How many commits the notes remote's branch holds.
    """
    return int(
        GitCommandRunner(repository.notes_remote_path).run(
            "rev-list", "--count", ScratchBranch.PERSONAL_NOTES
        )
    )


def collection(notes: ReviewCommentNotes) -> ReviewCommentCollection:
    """
    :param notes: The notes collected into.
    :return: A collection reading the recorded pull request and the recorded listing of
        what was updated since :data:`LAST_COLLECTION`.
    """
    github = RecordedGitHubClient(
        pages={
            UPSTREAM.issue_listing_path(
                IssueListing(state=IssueState.ALL, since=LAST_COLLECTION).query
            ): json.loads(TextFile(DatasetLocation.ISSUES_UPDATED_SINCE).read())
        }
    )
    return ReviewCommentCollection(notes, make_reader(pull_request_responses()), github)


# %% the first collection


def test_the_first_collection_reads_no_pull_request(notes):
    """
    With no last collection, nothing counts as updated since.
    """
    assert collection(notes).collect(NOW) == []


def test_the_first_collection_starts_the_record_from_now(notes):
    """
    The next collection reads what is updated from the first one on.
    """
    collection(notes).collect(NOW)
    notes.branch.fetch()

    assert notes.last_collection() == NOW


# %% a later collection


@pytest.fixture
def collected_before(notes: ReviewCommentNotes) -> ReviewCommentNotes:
    """
    The notes, last collected at :data:`LAST_COLLECTION`, holding the record of the pull
    request a resolve read since.
    """
    resolved = PullRequestReviewRecord(
        pull_request=PullRequestReference(UPSTREAM, RESOLVED_NUMBER),
        read_at=RESOLVED_AT,
        threads={},
    )
    notes.save(ReviewCommentWrite(records=(resolved,), collected_at=LAST_COLLECTION))
    return notes


def test_only_pull_requests_updated_since_and_read_by_no_resolve_are_read(
    collected_before,
):
    """
    The plain issue and the pull request a resolve read since its update are skipped.
    """
    assert collection(collected_before).collect(NOW) == [
        PullRequestReference(UPSTREAM, NUMBER)
    ]


def test_a_collected_pull_request_s_comments_are_saved(collected_before):
    """
    The pull request read is saved as read at the collection's time.
    """
    collection(collected_before).collect(NOW)
    collected_before.branch.fetch()

    assert collected_before.saved(NUMBER) == PullRequestReviewRecord.from_threads(
        PULL_REQUEST,
        make_reader(pull_request_responses()).read_review_threads(NUMBER),
        NOW,
    )


def test_a_collection_moves_the_last_collection_to_now(collected_before):
    """
    The next collection reads what is updated from this one on.
    """
    collection(collected_before).collect(NOW)
    collected_before.branch.fetch()

    assert collected_before.last_collection() == NOW


def test_a_collection_finding_nothing_unread_pushes_nothing(
    collected_before, scratch_repository
):
    """
    With every updated pull request read since, the notes branch is left as it is.
    """
    read_since = PullRequestReviewRecord(
        pull_request=PULL_REQUEST, read_at=NOW, threads={}
    )
    collected_before.save(ReviewCommentWrite(records=(read_since,)))
    commits = notes_commit_count(scratch_repository)

    collected = collection(collected_before).collect(NOW)

    assert (collected, notes_commit_count(scratch_repository)) == ([], commits)


def test_without_a_notes_branch_nothing_is_collected(scratch_repository):
    """
    A clone with no personal notes has nowhere to keep comments.
    """
    scratch_repository.resolve_notes_remote_to()
    notes = ReviewCommentNotes(
        UPSTREAM,
        PersonalNotesBranch(
            PersonalNotesLocation.resolve(scratch_repository.project_root, {}),
            GitCommandRunner(scratch_repository.project_root),
        ),
    )

    assert collection(notes).collect(NOW) is None
