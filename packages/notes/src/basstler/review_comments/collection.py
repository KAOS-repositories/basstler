"""
Saving at session start the review comments of the pull requests updated since the last
collection that no resolve read since.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime

from basstler.github.client import GitHubReader
from basstler.github.issue import IssueListing, IssueState
from basstler.github.repository import PullRequestReference
from basstler.github.rest_models import IssueUpdate
from basstler.review_comments.notes import ReviewCommentNotes, ReviewCommentWrite
from basstler.review_comments.records import PullRequestReviewRecord
from basstler.upstream_reviews.readers import PullRequestSource


@dataclass(frozen=True)
class ReviewCommentCollection:
    """
    Saves the review comments a repository gained since its last collection.
    """

    notes: ReviewCommentNotes
    """
    The repository's review comments, collected into.
    """

    pull_request_source: PullRequestSource
    """
    Reads the review threads of one of the repository's pull requests.
    """

    github: GitHubReader
    """
    Lists the repository's updated pull requests.
    """

    def collect(self, now: datetime) -> list[PullRequestReference] | None:
        """
        Save the comments of every pull request updated since the last collection whose
        record was read before that update, reading them side by side, and mark *now* as
        the last collection; the first collection only marks, and one finding nothing to
        read pushes nothing.

        :param now: When the collection runs.
        :return: The pull requests whose comments were saved, ``None`` when the
            repository has no personal-notes branch.
        """
        if self.notes.branch.fetch_if_present() is None:
            return None
        last_collection = self.notes.last_collection()
        if last_collection is None:
            self.notes.save(ReviewCommentWrite(collected_at=now))
            return []
        pull_requests = [
            PullRequestReference(self.notes.repository, number)
            for number in self.unread_since(last_collection)
        ]
        if not pull_requests:
            return []
        with ThreadPoolExecutor() as executor:
            threads = executor.map(
                self.pull_request_source.read_review_threads,
                [pull_request.number for pull_request in pull_requests],
            )
            records = tuple(
                PullRequestReviewRecord.from_threads(pull_request, read, now)
                for pull_request, read in zip(pull_requests, threads, strict=True)
            )
        self.notes.save(ReviewCommentWrite(records, collected_at=now))
        return pull_requests

    def unread_since(self, last_collection: datetime) -> list[int]:
        """
        :param last_collection: When comments were last collected.
        :return: The pull requests updated since then whose saved record, if any, was
            read before their last update.
        """
        listing = IssueListing(state=IssueState.ALL, since=last_collection)
        updates = [
            IssueUpdate.from_json(entry)
            for entry in self.github.get_entries(
                self.notes.repository.issue_listing_path(listing.query)
            )
        ]
        return [
            update.number
            for update in updates
            if update.pull_request_web_page is not None
            and not self._read_since(update.number, update.updated_at)
        ]

    def _read_since(self, number: int, updated_at: datetime) -> bool:
        """
        :param number: A pull request's number.
        :param updated_at: When it last changed.
        :return: Whether its saved record was read no earlier than that.
        """
        saved = self.notes.saved(number)
        return saved is not None and saved.was_read_since(updated_at)
