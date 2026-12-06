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
from basstler.github.client import HttpMethod, RepositoryWrite
from basstler.github.post import GitHubPost, PostMarkdown
from basstler.github.pull_request_record import AccountField
from basstler.json_model import JSONModel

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


@dataclass(frozen=True)
class Issue(JSONModel):
    """
    One issue of a repository.
    """

    number: int
    """
    Its number in the repository.
    """

    url: str
    """
    Its page on GitHub.
    """

    title: str
    """
    Its title.
    """

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Issue:
        return cls(data["number"], data["html_url"], data["title"])


@dataclass(frozen=True)
class AuthoredIssue(Issue):
    """
    One issue of a repository, with who opened it and who it is assigned to.
    """

    author_login: str
    """
    The login of the account that opened it.
    """

    assignee_logins: tuple[str, ...]
    """
    The logins of the accounts it is assigned to.
    """

    is_pull_request: bool
    """
    Whether it is a pull request, which the issues API lists among the issues.
    """

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> AuthoredIssue:
        """
        :meth:`Issue.from_json`, also reading who opened the issue, who it is assigned
        to and whether it is a pull request.
        """
        return cls(
            data["number"],
            data["html_url"],
            data["title"],
            author_login=data["user"][AccountField.LOGIN],
            assignee_logins=tuple(
                assignee[AccountField.LOGIN] for assignee in data["assignees"]
            ),
            is_pull_request="pull_request" in data,
        )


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
