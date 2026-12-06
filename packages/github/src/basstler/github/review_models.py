"""
Models of a pull request's reviews and review threads, as GitHub's GraphQL API returns
them.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any

from pydantic import ConfigDict, Field, model_validator

from basstler.class_property import classproperty
from basstler.github.graphql import GraphQLConnection
from basstler.github.states import PullRequestState, ReviewState
from basstler.json_model import RenamedKeys, ValidatedJSONModel

# %% the report's thread markers


class ThreadMarker(StrEnum):
    """
    The annotations a thread can carry in the report.
    """

    RESOLVED = "resolved"
    OUTDATED = "outdated"


# %% models mirroring the data


class Author(ValidatedJSONModel):
    """
    Whoever wrote a comment or submitted a review.
    """

    login: str
    """
    Their GitHub login, or a placeholder when the account is gone.
    """

    @classproperty
    def unknown_login(cls) -> str:
        """
        Stands in for the author of a comment whose account no longer exists.
        """
        return "(unknown)"

    @model_validator(mode="before")
    @classmethod
    def read_deleted_account(cls, data: Any) -> Any:
        """
        :param data: The ``author`` object, which GitHub reports as null for a deleted
            account.
        :return: The object, with :attr:`unknown_login` standing in for a deleted one.
        """
        if data is None:
            return {"login": cls.unknown_login}
        return data


class ReviewComment(ValidatedJSONModel):
    """
    One comment inside a review thread, read under its field names.

    Each shape GitHub reports a comment in is a subclass renaming the keys it spells
    its own way.
    """

    database_identifier: int
    """
    GitHub's numeric identifier, the one that appears in comment permalinks.
    """

    author: Author
    """
    Whoever wrote the comment.
    """

    body: str
    """
    The comment text, exactly as written.
    """

    quoted_code: str
    """
    The diff hunk the comment was written on, empty for a comment on a whole file.
    """

    created_at: str
    """
    When the comment was posted, as an ISO 8601 timestamp.
    """

    page_url: str
    """
    The permalink to this comment.
    """


class ThreadComment(
    ReviewComment,
    config=ConfigDict(
        alias_generator=RenamedKeys(
            {
                "database_identifier": "databaseId",
                "quoted_code": "diffHunk",
                "created_at": "createdAt",
                "page_url": "url",
            }
        )
    ),
):
    """
    A review comment, as GraphQL lists it in its thread.
    """


class ReviewThreadState(ValidatedJSONModel):
    """
    One review thread of a pull request, and whether it still asks for an answer.
    """

    identifier: Annotated[str, Field(alias="id")]
    """
    GitHub's node identifier for the thread.
    """

    is_resolved: Annotated[bool, Field(alias="isResolved")]
    """
    Whether a reviewer has marked the thread resolved.
    """


class ReviewThread(ReviewThreadState):
    """
    A conversation anchored to one location in the pull request's diff.
    """

    is_outdated: Annotated[bool, Field(alias="isOutdated")]
    """
    Whether the diff hunk the thread was anchored to has since changed.
    """

    path: str
    """
    The file the thread is attached to.
    """

    line: int | None
    """
    The line the thread is attached to, absent once the hunk is outdated.
    """

    comments: GraphQLConnection[ThreadComment]
    """
    Every comment in the thread, oldest first.
    """

    @property
    def location(self) -> str:
        """:return: The thread's ``path:line``, or just its path when it is outdated."""
        if self.line is None:
            return self.path
        return f"{self.path}:{self.line}"

    @property
    def markers(self) -> list[ThreadMarker]:
        """:return: The annotations this thread carries."""
        carried = []
        if self.is_resolved:
            carried.append(ThreadMarker.RESOLVED)
        if self.is_outdated:
            carried.append(ThreadMarker.OUTDATED)
        return carried


class Review(ValidatedJSONModel):
    """
    A submitted review, separate from the threads it may have opened.
    """

    author: Author
    """
    Whoever submitted the review.
    """

    state: ReviewState
    """
    The verdict the reviewer submitted.
    """

    body: str
    """
    The review's summary text, which is often empty.
    """

    submitted_at: Annotated[str, Field(alias="submittedAt")]
    """
    When the review was submitted, as an ISO 8601 timestamp.
    """

    @property
    def says_something(self) -> bool:
        """
        Whether the review carries a body or a verdict, unlike the empty comment GitHub
        files for each reply in a thread.
        """
        return bool(self.body.strip()) or self.state is not ReviewState.COMMENTED


class BranchPullRequest(ValidatedJSONModel):
    """
    One pull request found by searching the upstream for a head branch.
    """

    number: int
    """
    Its number on the upstream repository.
    """

    state: PullRequestState
    """
    Its lifecycle state.
    """

    head_owner: Annotated[Author, Field(alias="headRepositoryOwner")]
    """
    The owner of the repository the head branch lives in.
    """


class PageInfo(ValidatedJSONModel):
    """
    Where one page of a paged list stands in the whole list.
    """

    has_next_page: Annotated[bool, Field(alias="hasNextPage")]
    """
    Whether another page follows.
    """

    end_cursor: Annotated[str | None, Field(alias="endCursor")]
    """
    The cursor to request that next page with.
    """


class ReviewPage(ValidatedJSONModel):
    """
    One page of submitted reviews, with where it stands in the whole list.
    """

    reviews: Annotated[list[Review], Field(alias="nodes")]
    """
    The reviews on this page, oldest first.
    """

    page_info: Annotated[PageInfo, Field(alias="pageInfo")]
    """
    Whether another page follows, and the cursor to request it with.
    """


class ReviewThreadPage(ValidatedJSONModel):
    """
    One page of review threads, with where it stands in the whole list.
    """

    threads: Annotated[list[ReviewThread], Field(alias="nodes")]
    """
    The threads on this page.
    """

    page_info: Annotated[PageInfo, Field(alias="pageInfo")]
    """
    Whether another page follows, and the cursor to request it with.
    """
