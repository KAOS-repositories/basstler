"""
The saved form of a pull request's review comments.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import Field

from basstler.github.repository import PullRequestReference
from basstler.github.review_models import ReviewThread
from basstler.github.wire_form import PullRequestNumber
from basstler.json_model import ValidatedJSONModel

# %% a pull request's threads


class PullRequestReviewRecord(ValidatedJSONModel):
    """
    One pull request's review threads, as a read found them.
    """

    pull_request: Annotated[
        PullRequestReference, Field(alias="number"), PullRequestNumber()
    ]
    """
    The pull request, on the repository whose notes keep the record.
    """

    read_at: datetime
    """
    When its threads were read.
    """

    threads: dict[int, ReviewThread]
    """
    Every thread that still has a comment, keyed by its id: the id of its first comment,
    which GraphQL and REST report alike.
    """

    @classmethod
    def from_threads(
        cls,
        pull_request: PullRequestReference,
        threads: list[ReviewThread],
        read_at: datetime,
    ) -> PullRequestReviewRecord:
        """
        :param pull_request: The pull request read.
        :param threads: Its review threads, as read.
        :param read_at: When they were read.
        :return: Its threads, as saved.
        """
        return cls(
            pull_request=pull_request,
            read_at=read_at,
            threads={
                thread.comments[0].database_identifier: thread
                for thread in threads
                if thread.comments
            },
        )

    def was_read_since(self, update: datetime) -> bool:
        """
        :param update: When the pull request last changed.
        :return: Whether this record was read no earlier than that change.
        """
        return self.read_at >= update


# %% the collections


class CollectionMark(ValidatedJSONModel):
    """
    When a session start last collected the review comments of updated pull requests.
    """

    collected_at: datetime
    """
    The time the collection listed the updated pull requests at.
    """
