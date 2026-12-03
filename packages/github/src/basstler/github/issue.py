"""
A GitHub issue and its comments, and the requests that open, comment on, close and
list issues.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Annotated, Any, Literal
from urllib.parse import urlencode

from pydantic import AliasPath, Field

from basstler.class_property import classproperty
from basstler.github.client import HttpMethod, RepositoryWrite
from basstler.github.issue_reference import IssueReference
from basstler.github.post import GitHubPost, PostMarkdown
from basstler.github.review_models import Author
from basstler.json_model import JSONModel, ValidatedJSONModel

# %% the values an issue's state is written in


class IssueState(StrEnum):
    """
    The states an issue is listed or set in.
    """

    OPEN = "open"
    CLOSED = "closed"


class IssueSort(StrEnum):
    """
    What a listing of issues is ordered by.
    """

    CREATED = "created"
    """
    When each issue was opened.
    """


class SortDirection(StrEnum):
    """
    Which way a listing is ordered.
    """

    DESCENDING = "desc"
    """
    Newest or largest first.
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


class IssueRecord(Issue):
    """
    An issue or pull request as the issues API describes it, for working on it.
    """

    title: str
    """
    Its title.
    """

    body: str | None
    """
    Its description's Markdown, ``None`` when it has none.
    """

    author: Annotated[Author, Field(alias="user")]
    """
    Whoever opened it.
    """

    assignees: list[Author]
    """
    Everyone it is assigned to.
    """

    state: IssueState
    """
    Whether it is open or closed.
    """

    pull_request_links: Annotated[
        dict[str, Any] | None, Field(alias="pull_request")
    ] = None
    """
    The addresses of the pull request it is, ``None`` for an issue.
    """

    @property
    def is_pull_request(self) -> bool:
        """
        Whether the number is a pull request's rather than an issue's.
        """
        return self.pull_request_links is not None

    @property
    def assignee_logins(self) -> set[str]:
        """
        The logins of everyone it is assigned to.
        """
        return {assignee.login for assignee in self.assignees}


class TimelineCrossReference(ValidatedJSONModel):
    """
    An event of an issue's timeline recording that another issue or pull request
    mentioned it.
    """

    source: Annotated[IssueRecord, Field(validation_alias=AliasPath("source", "issue"))]
    """
    The issue or pull request that mentioned it.
    """

    @classmethod
    def open_pull_requests_in(
        cls, events: list[dict[str, Any]]
    ) -> list[IssueReference]:
        """
        :param events: An issue's timeline, as the timeline API lists it.
        :return: Every open pull request that mentioned the issue, oldest mention
            first, once each.
        """
        mentions = [
            cls.from_json(event).source
            for event in events
            if event["event"] == "cross-referenced"
        ]
        references = [
            IssueReference.from_page_url(mention.url)
            for mention in mentions
            if mention.is_pull_request and mention.state is IssueState.OPEN
        ]
        return list(dict.fromkeys(references))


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


class IssueAssignment(IssueWrite):
    """
    Adding people to an issue's assignees.
    """

    assignees: list[str]
    """
    The logins to add.
    """

    @classproperty
    def method(cls) -> HttpMethod:
        return HttpMethod.POST

    @property
    def path(self) -> str:
        return self.repository.issue_assignees_path(self.number)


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
    The query narrowing a listing of a repository's issues, which also lists its pull
    requests.
    """

    labels: str | None = None
    """
    The label every listed issue carries, ``None`` for any.
    """

    state: IssueState = IssueState.OPEN
    """
    The state every listed issue is in.
    """

    per_page: int | None = None
    """
    How many issues the listing holds, ``None`` for GitHub's default.
    """

    creator: str | None = None
    """
    The login of whoever opened every listed issue, ``None`` for anyone.
    """

    sort: IssueSort | None = None
    """
    What the listing is ordered by, ``None`` for GitHub's default.
    """

    direction: SortDirection | None = None
    """
    Which way it is ordered, ``None`` for GitHub's default.
    """

    @property
    def query(self) -> str:
        """
        The listing's query string, naming only the filters that are set.
        """
        return urlencode(
            {key: value for key, value in asdict(self).items() if value is not None}
        )


@dataclass(frozen=True)
class RecentIssues:
    """
    A repository's most recently opened open issues, pull requests left out.
    """

    count: int
    """
    How many issues.
    """

    author: str | None = None
    """
    The login of whoever opened every one, ``None`` for anyone.
    """

    def listing(self, page_size: int) -> IssueListing:
        """
        :param page_size: How many entries the listing's page holds.
        :return: The listing whose first :attr:`count` issues they are, once its pull
            requests are left out.
        """
        return IssueListing(
            per_page=page_size,
            creator=self.author,
            sort=IssueSort.CREATED,
            direction=SortDirection.DESCENDING,
        )
