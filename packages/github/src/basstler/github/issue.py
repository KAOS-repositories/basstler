"""
A GitHub issue and its comments, and the requests that open, comment on, close and
list issues.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal
from urllib.parse import urlencode

from pydantic import Field

from basstler.class_property import classproperty
from basstler.github.account import GitHubAccount
from basstler.github.client import HttpMethod, RepositoryWrite
from basstler.github.post import GitHubPost, PostMarkdown
from basstler.github.web_url import HasWebUrl
from basstler.json_model import JSONModel, ValidatedJSONModel

MAXIMUM_ISSUES_PER_PAGE = 100
"""
The most issues GitHub lists on one page.
"""

# %% the values an issue's state is written in


class IssueState(StrEnum):
    """
    The states an issue is listed or set in.
    """

    OPEN = "open"
    CLOSED = "closed"

    ALL = "all"
    """
    Every issue, open or closed: a listing's filter, never a state to set.
    """


class ClosingReason(StrEnum):
    """
    Why an issue is closed.
    """

    COMPLETED = "completed"
    """
    What the issue asked for is done.
    """


# %% an issue as GitHub returns it


class Issue(ValidatedJSONModel):
    """
    One issue of a repository.
    """

    number: int
    """
    Its number in the repository.
    """

    url: Annotated[str, Field(alias="html_url")]
    """
    Its page on GitHub.
    """

    title: str
    """
    Its title.
    """


class AuthoredIssue(Issue):
    """
    One issue of a repository, with who opened it and who it is assigned to.
    """

    author: Annotated[GitHubAccount, Field(alias="user")]
    """
    The account that opened it.
    """

    assignees: tuple[GitHubAccount, ...]
    """
    The accounts it is assigned to.
    """

    pull_request_links: Annotated[
        dict[str, Any] | None, Field(alias="pull_request")
    ] = None
    """
    Where its pull request is read from, ``None`` for an issue that is no pull request:
    the issues API lists pull requests among the issues.
    """

    def is_assigned_only_to_others(self, account: GitHubAccount | None) -> bool:
        """
        :param account: The account the ranking is for, ``None`` when it is unknown.
        :return: Whether the issue has assignees and that account is none of them.
        """
        return bool(self.assignees) and account not in self.assignees


# %% what is sent to GitHub


class NewIssue(RepositoryWrite):
    """
    An issue to open.
    """

    title: str
    """
    The issue's title.
    """

    body: Annotated[GitHubPost, PostMarkdown()]
    """
    The issue's description.
    """

    labels: list[str]
    """
    The names of the labels it is opened with.
    """

    @classproperty
    def method(cls) -> HttpMethod:
        return HttpMethod.POST

    @property
    def path(self) -> str:
        return self.repository.issues_path


class IssueWrite(RepositoryWrite, ABC):
    """
    A change to one issue or pull request, which GitHub numbers alike.
    """

    number: Annotated[int, Field(exclude=True)]
    """
    The issue's or pull request's number in the repository.
    """


class IssueComment(IssueWrite):
    """
    A comment on an issue or pull request, as it is posted.
    """

    body: Annotated[GitHubPost, PostMarkdown()]
    """
    The comment.
    """

    @classproperty
    def method(cls) -> HttpMethod:
        return HttpMethod.POST

    @property
    def path(self) -> str:
        return self.repository.issue_comments_path(self.number)


class IssueCommentEdit(RepositoryWrite):
    """
    A new body for a comment already posted on an issue or pull request.
    """

    comment: Annotated[int, Field(exclude=True)]
    """
    The comment's own number, unique across the repository.
    """

    body: Annotated[GitHubPost, PostMarkdown()]
    """
    The comment's new body.
    """

    @classproperty
    def method(cls) -> HttpMethod:
        return HttpMethod.PATCH

    @property
    def path(self) -> str:
        return self.repository.issue_comment_path(self.comment)


class ListedIssueComment(HasWebUrl):
    """
    One comment of an issue or pull request, as its comment listing describes it.
    """

    identifier: Annotated[int, Field(alias="id")]
    """
    The comment's own number, unique across the repository.
    """

    body: str
    """
    The comment's Markdown.
    """

    updated_at: datetime
    """
    When the comment was posted or last edited.
    """


@dataclass(frozen=True)
class PostedIssueComment(JSONModel):
    """
    A comment GitHub has recorded, with who posted it and when.
    """

    body: str
    """
    The comment's Markdown.
    """

    author_login: str
    """
    The GitHub login of whoever posted the comment.
    """

    created_at: str
    """
    When the comment was posted, as GitHub's ISO 8601 timestamp.
    """

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> PostedIssueComment:
        return cls(data["body"], data["user"]["login"], data["created_at"])

    def to_json(self) -> dict[str, Any]:
        """
        :return: The comment in the shape GitHub's issue-comments API returns it.
        """
        return {
            "body": self.body,
            "user": {"login": self.author_login},
            "created_at": self.created_at,
        }

    def formatted(self) -> str:
        """
        :return: The comment as a ``[<login> @ <created_at>]`` line, then its body.
        """
        return f"[{self.author_login} @ {self.created_at}]\n{self.body}"


class IssueClosing(IssueWrite):
    """
    The closing of an issue.
    """

    closing_reason: Annotated[ClosingReason | None, Field(alias="state_reason")] = None
    """
    Why it is closed, or ``None`` to leave the reason unset.
    """

    state: Literal[IssueState.CLOSED] = IssueState.CLOSED
    """
    The state the issue is set to.
    """

    @classproperty
    def method(cls) -> HttpMethod:
        return HttpMethod.PATCH

    @property
    def path(self) -> str:
        return self.repository.issue_path(self.number)


@dataclass(frozen=True)
class IssueListing:
    """
    The query narrowing a listing of a repository's issues.
    """

    labels: str | None = None
    """
    The label every listed issue carries, ``None`` for issues with any labels.
    """

    state: IssueState = IssueState.OPEN
    """
    The state every listed issue is in.
    """

    per_page: int = MAXIMUM_ISSUES_PER_PAGE
    """
    How many issues the listing holds.
    """

    since: datetime | None = None
    """
    The earliest last update a listed issue has, ``None`` for any.
    """

    @property
    def query(self) -> str:
        """
        The listing's query string, leaving out every filter not set.
        """
        parameters = {
            **asdict(self),
            "since": None if self.since is None else self.since.isoformat(),
        }
        return urlencode(
            {key: value for key, value in parameters.items() if value is not None}
        )
