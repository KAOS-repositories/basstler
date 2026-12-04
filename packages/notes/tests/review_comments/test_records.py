"""
Tests for review_comments/records.py: the saved form of a pull request's review threads.
"""

from __future__ import annotations

from datetime import UTC, datetime

from basstler.github.repository import HasRepository
from basstler.review_comments.records import PullRequestReviewRecord

from basstler_testing.upstream_reviews.recorded_rest_pull_request import (
    NUMBER,
    ROUTE,
    UPSTREAM,
    make_reader,
    pull_request_responses,
    read_over_graphql,
)
from basstler_testing.upstream_reviews.replay import RecordedRestResponse

READ_AT = datetime(2026, 8, 6, 12, tzinfo=UTC)
"""
When the recorded pull request is taken to have been read.
"""

# %% threads by id


def test_each_thread_is_kept_under_the_id_of_its_first_comment():
    """
    The id the REST route lists first for each thread keys it.
    """
    snapshot = make_reader(pull_request_responses()).read_current_state(NUMBER)

    record = PullRequestReviewRecord.from_snapshot(snapshot, READ_AT)

    assert record.threads == dict(
        zip(
            [
                entry["comment_ids"][0]
                for entry in RecordedRestResponse.REVIEW_THREADS.load()
            ],
            snapshot.threads,
            strict=True,
        )
    )


def test_a_thread_is_kept_under_the_same_id_whichever_reader_read_it():
    """
    A session reads over REST and a runner over GraphQL; both save a thread alike.
    """
    over_rest = PullRequestReviewRecord.from_snapshot(
        make_reader(pull_request_responses()).read_current_state(NUMBER), READ_AT
    )
    over_graphql = PullRequestReviewRecord.from_snapshot(read_over_graphql(), READ_AT)

    assert list(over_rest.threads) == list(over_graphql.threads)


def test_a_thread_whose_comments_are_all_gone_is_left_out():
    """
    A thread with no comment left has nothing to save.
    """
    responses = pull_request_responses()
    threads = RecordedRestResponse.REVIEW_THREADS.load()
    threads[0]["comment_ids"] = [1]
    responses[ROUTE.review_threads(NUMBER)] = threads

    record = PullRequestReviewRecord.from_snapshot(
        make_reader(responses).read_current_state(NUMBER), READ_AT
    )

    assert list(record.threads) == [entry["comment_ids"][0] for entry in threads[1:]]


# %% the saved form


def test_a_record_reads_back_from_its_saved_form_in_its_repository():
    """
    The saved form names the pull request by number; its repository is the notes'.
    """
    record = PullRequestReviewRecord.from_snapshot(
        make_reader(pull_request_responses()).read_current_state(NUMBER), READ_AT
    )

    assert (
        PullRequestReviewRecord.from_json(record.to_json(), HasRepository(UPSTREAM))
        == record
    )


def test_a_record_was_read_since_an_update_no_later_than_its_read():
    """
    An update at the moment of the read counts as read.
    """
    record = PullRequestReviewRecord.from_snapshot(
        make_reader(pull_request_responses()).read_current_state(NUMBER), READ_AT
    )

    assert [
        record.was_read_since(datetime(2026, 8, 6, hour, tzinfo=UTC))
        for hour in (11, 12, 13)
    ] == [True, True, False]
