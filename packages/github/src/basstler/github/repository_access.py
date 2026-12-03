"""
Reading and writing a repository's pull requests and labels.

The reading and the writing halves are declared separately, so a caller that must not
write - the board export - can be handed a reader and provably cannot. Every write here
was probed against the live API first: a pull request's *base branch* is the one the
credential a session carries is refused, which is why retargeting is reported for a
caller to perform rather than performed.
"""

from __future__ import annotations

import urllib.parse
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum, StrEnum
from typing import Any

from basstler.github.client import GitHubClient, GitHubRestClient
from basstler.github.issue import (
    ClosingReason,
    IssueAssignment,
    IssueClosing,
    IssueComment,
    IssueRecord,
    PostedIssueComment,
    RecentIssues,
    TimelineCrossReference,
)
from basstler.github.issue_reference import IssueReference
from basstler.github.post import GitHubPost
from basstler.github.label import LabelReplacement, NewLabel, RepositoryLabel
from basstler.github.pull_request import PullRequestDescription
from basstler.github.pull_request_ends import PullRequestEnds
from basstler.github.pull_request_models import CheckStatus
from basstler.github.pull_request_record import (
    AccountField,
    CommitChecks,
    PullRequestRecord,
)
from basstler.github.pull_request_state import PullRequestState
from basstler.github.repository import HasRepository, Repository
from basstler.github.rest_models import (
    RestCheckRunPage,
    RestCombinedStatusPage,
)
from basstler.github.states import CombinedCheckState
from basstler.github.tooling_labels import GitHubLabel
from basstler.github.web_page import WebPage

# %% what a pass reads and writes


@dataclass(frozen=True)
class PullRequestReader(ABC):
    """
    Reading the pull-request state a pass derives from.

    Implementations inherit rather than merely match the shape, so one that omits a read
    is refused when it is constructed rather than when the missing call is first made.
    """

    @abstractmethod
    def open_pull_requests(self) -> list[PullRequestRecord]:
        """:return: Every open pull request on the fork."""

    @abstractmethod
    def pull_request(self, number: int) -> PullRequestRecord:
        """:param number: The pull request to read.
        :return: That pull request."""


@dataclass(frozen=True)
class PullRequestWriter(ABC):
    """
    The writes a pass makes, each one probed against the live API first.

    Every one of them is available to the credential a session carries; a pull request's
    *base branch* is the single write that is not, which is why reparenting is the
    caller's job and none of this is.
    """

    @abstractmethod
    def replace_labels(self, number: int, labels: Sequence[str]) -> None:
        """:param number: The pull request to write.
        :param labels: The complete label set it must end up with."""

    @abstractmethod
    def add_comment(self, number: int, post: GitHubPost) -> str:
        """:param number: The pull request to comment on.
        :param post: The comment.
        :return: The comment's URL."""

    @abstractmethod
    def set_description(self, number: int, body: str) -> None:
        """:param number: The pull request to write.
        :param body: The new description."""

    @abstractmethod
    def close_pull_request(self, number: int) -> None:
        """:param number: The pull request to close, as completed."""


@dataclass(frozen=True)
class ForkPullRequests(PullRequestReader, PullRequestWriter, ABC):
    """
    Everything a pass does to the fork's pull requests.

    A pass reads state and writes back to the same fork, so the two halves are named
    together wherever both are needed; the board export takes the reading half alone,
    which is what keeps an export from being able to write.
    """


@dataclass(frozen=True)
class RepositoryLabels(ABC):
    """
    The labels a repository carries, and adding one it lacks.
    """

    @abstractmethod
    def labels(self) -> set[str]:
        """:return: The name of every label the repository carries."""

    @abstractmethod
    def create_label(self, label: GitHubLabel) -> None:
        """:param label: The label to add, described by its purpose."""


@dataclass(frozen=True)
class CredentialHolder(ABC):
    """
    Telling whose credential a client calls GitHub with.
    """

    @abstractmethod
    def authenticated_login(self) -> str:
        """:return: The login of the account the credential belongs to."""


class GitHubPath(StrEnum):
    """
    The API routes that are not below a repository, ``/``-separated on every platform.
    """

    AUTHENTICATED_USER = "/user"
    """
    The account the request's credential belongs to.
    """


class GitHubRepositoryPath(StrEnum):
    """
    The API routes below a repository, ``/``-separated on every platform.
    """

    PULL_REQUESTS = "/pulls"
    """
    The repository's pull requests.
    """

    LABELS = "/labels"
    """
    The labels defined on the repository.
    """

    COMMITS = "/commits"
    """
    The repository's commits.
    """


class CommitReport(StrEnum):
    """
    The listings reported against one commit, below :attr:`GitHubRepositoryPath.COMMITS`.
    """

    CHECK_RUNS = "check-runs"
    """
    The check runs reported against it.
    """

    STATUS = "status"
    """
    The commit statuses posted against it.
    """


MAXIMUM_PULL_REQUESTS_PER_PAGE = 100
"""
The most pull requests one page of GitHub's pull request listing holds.
"""


class ListingParameter(StrEnum):
    """
    The query parameters a paged listing takes.
    """

    STATE = "state"
    """
    Which pull requests to list, by state.
    """

    PAGE_SIZE = "per_page"
    """
    How many entries one page holds.
    """

    HEAD = "head"
    """
    The branch the pull requests are opened from, as ``owner:branch``.
    """

    BASE = "base"
    """
    The branch the pull requests merge into.
    """

    SINCE = "since"
    """
    The time, as ISO 8601, before which nothing is listed.
    """


@dataclass(frozen=True)
class PullRequestListingSpecification:
    """
    One filter the pull request list API takes: what it is asked for by, and which
    :class:`PullRequestState` values it lets through.
    """

    query: str
    """
    The value the list API's ``state`` parameter takes for this filter.
    """

    states: tuple[PullRequestState, ...]
    """
    The pull request states this filter lets through.
    """

    def path_on(self, repository: Repository) -> str:
        """
        :param repository: The repository the pull requests are opened on.
        :return: The REST path listing the first page of its pull requests this filter
            lets through.
        """
        return self._path(repository, {})

    def path_between(self, ends: PullRequestEnds) -> str:
        """
        :param ends: The branches the pull requests join.
        :return: The REST path listing the pull requests from *ends*' head into its base
            this filter lets through.
        """
        return self._path(
            ends.base.repository,
            {
                ListingParameter.HEAD: ends.head.repository.branch_label(ends.head),
                ListingParameter.BASE: ends.base.name,
            },
        )

    def _path(
        self, repository: Repository, filters: Mapping[ListingParameter, str]
    ) -> str:
        """
        :param repository: The repository the pull requests are opened on.
        :param filters: Further filters of the listing.
        :return: The REST path listing a full first page of them.
        """
        query = urllib.parse.urlencode(
            {
                ListingParameter.STATE: self.query,
                ListingParameter.PAGE_SIZE: MAXIMUM_PULL_REQUESTS_PER_PAGE,
                **filters,
            },
            safe=":",
        )
        return f"{repository.pull_requests_path}?{query}"


class PullRequestListState(PullRequestListingSpecification, Enum):
    """
    The pull request states the list API filters on: each :class:`PullRequestState` a
    pull request reports, plus every state at once.

    Each member *is* a :class:`PullRequestListingSpecification`, written as its fields
    in declaration order - ``query``, then ``states`` - which the enum passes straight to
    the dataclass.
    """

    OPEN = PullRequestState.OPEN.value, (PullRequestState.OPEN,)
    """
    Pull requests whose state is :attr:`PullRequestState.OPEN`: drafts and those ready
    for review alike.
    """

    CLOSED = PullRequestState.CLOSED.value, (PullRequestState.CLOSED,)
    """
    Pull requests whose state is :attr:`PullRequestState.CLOSED`: merged and closed
    unmerged alike.
    """

    ALL = "all", tuple(PullRequestState)
    """
    Every pull request, whatever its :class:`PullRequestState`.
    """


# %% the client that makes the calls


@dataclass(frozen=True)
class GitHubRepository(
    HasRepository, ForkPullRequests, CommitChecks, RepositoryLabels, CredentialHolder
):
    """
    Every pull-request, issue and label call this tooling makes, against one repository.
    """

    client: GitHubClient
    """
    How the calls reach GitHub.
    """

    page_size: int = 100
    """
    How many pull requests, labels or checks to ask for per page.
    """

    @classmethod
    def from_environment(cls, repository: Repository) -> GitHubRepository:
        """
        Build a client from whichever credential the environment carries.

        :param repository: The repository to read and write.
        :return: The client.
        """
        return cls(repository, GitHubRestClient())

    def open_pull_requests(self) -> list[PullRequestRecord]:
        """:return: Every open pull request on the repository, oldest page first."""
        return self._pull_requests_in_state(PullRequestListState.OPEN)

    def all_pull_requests(self) -> list[PullRequestRecord]:
        """:return: Every pull request on the repository, open or closed."""
        return self._pull_requests_in_state(PullRequestListState.ALL)

    def issue(self, number: int) -> IssueRecord:
        """:param number: The issue or pull request to read.
        :return: It, as the issues API describes it."""
        return IssueRecord.from_json(
            self.client.get(f"/{self.repository.issue_path(number)}")
        )

    def issue_comments_since(
        self, number: int, since: datetime | None
    ) -> list[PostedIssueComment]:
        """
        :param number: The issue or pull request whose comments to read.
        :param since: The time before which none is read, ``None`` to read every one.
        :return: Its comments, oldest first.
        """
        filters = {ListingParameter.PAGE_SIZE: self.page_size}
        if since is not None:
            filters[ListingParameter.SINCE] = since.isoformat()
        path = self.repository.issue_comments_path(number)
        return [
            PostedIssueComment.from_json(comment)
            for comment in self.client.get_entries(
                f"/{path}?{urllib.parse.urlencode(filters)}"
            )
        ]

    def pull_requests_mentioning(self, number: int) -> list[IssueReference]:
        """
        :param number: An issue.
        :return: Every open pull request that mentions it, oldest mention first.
        """
        query = urllib.parse.urlencode({ListingParameter.PAGE_SIZE: self.page_size})
        return TimelineCrossReference.open_pull_requests_in(
            self.client.get_entries(
                f"/{self.repository.issue_timeline_path(number)}?{query}"
            )
        )

    def recent_issues(self, recent: RecentIssues) -> list[IssueRecord]:
        """
        :param recent: Which issues to read.
        :return: Them, newest first; fewer when a page of the listing holds fewer.
        """
        listed = [
            IssueRecord.from_json(entry)
            for entry in self.client.get(
                f"/{self.repository.issues_path}?{recent.listing(self.page_size).query}"
            )
        ]
        return [issue for issue in listed if not issue.is_pull_request][: recent.count]

    def assign_issue(self, number: int, login: str) -> None:
        """
        :param number: The issue to assign.
        :param login: The account to add to its assignees.
        """
        self.client.send(IssueAssignment(self.repository, number, [login]))

    def _pull_requests_in_state(
        self, state: PullRequestListState
    ) -> list[PullRequestRecord]:
        """
        Read every page of pull requests in one state.

        :param state: Which pull requests to list.
        :return: Them, oldest page first.
        """
        return self._every_entry(
            GitHubRepositoryPath.PULL_REQUESTS, {ListingParameter.STATE: state.query}
        )

    def labels(self) -> set[str]:
        return {
            RepositoryLabel.from_json(label).name
            for label in self._every_entry(GitHubRepositoryPath.LABELS, {})
        }

    def create_label(self, label: GitHubLabel) -> None:
        self.client.send(
            NewLabel(self.repository, RepositoryLabel(label, label.purpose))
        )

    def check_state(self, commit: str) -> CombinedCheckState:
        runs = [
            run
            for page in self.client.get_pages(
                self._listing(self._commit_report(commit, CommitReport.CHECK_RUNS), {})
            )
            for run in RestCheckRunPage.from_json(page).check_runs
        ]
        statuses = [
            status
            for page in self.client.get_pages(
                self._listing(self._commit_report(commit, CommitReport.STATUS), {})
            )
            for status in RestCombinedStatusPage.from_json(page).statuses
        ]
        checks = CheckStatus.over(runs + statuses)
        return CombinedCheckState.NOT_REPORTED if checks is None else checks.state

    @staticmethod
    def _commit_report(commit: str, report: CommitReport) -> str:
        """:param commit: The commit reported against.
        :param report: Which of its listings to read.
        :return: The listing's path below the repository."""
        return f"{GitHubRepositoryPath.COMMITS}/{commit}/{report}"

    def authenticated_login(self) -> str:
        account = self.client.get(str(GitHubPath.AUTHENTICATED_USER))
        return str(account[AccountField.LOGIN])

    def _every_entry(
        self, path: GitHubRepositoryPath, filters: Mapping[ListingParameter, str]
    ) -> list[dict[str, Any]]:
        """
        Read a listing below the repository whose pages are lists, to its end.

        :param path: The listing's path below the repository.
        :param filters: The query parameters narrowing the listing.
        :return: Every entry, first page first.
        """
        return self.client.get_entries(self._listing(str(path), filters))

    def _listing(self, path: str, filters: Mapping[ListingParameter, str]) -> str:
        """
        :param path: A listing's path below the repository.
        :param filters: The query parameters narrowing it.
        :return: Its path below the API root, asking for full pages.
        """
        query = urllib.parse.urlencode(
            {**filters, ListingParameter.PAGE_SIZE: self.page_size}
        )
        return self._path(f"{path}?{query}")

    def _path(self, path: str) -> str:
        """
        :param path: A path below the repository, starting with a slash.
        :return: It below the API root.
        """
        return f"/{self.repository.api_path}{path}"

    def pull_request(self, number: int) -> PullRequestRecord:
        """:param number: The pull request to read.
        :return: That pull request."""
        return self.client.get(
            self._path(f"{GitHubRepositoryPath.PULL_REQUESTS}/{number}")
        )

    def replace_labels(self, number: int, labels: Sequence[str]) -> None:
        """
        Write a pull request's complete label set.

        :param number: The pull request to write.
        :param labels: The complete set it must end up with, computed by
            :meth:`stack.LabelWrite.replacing` - this call replaces rather than adds.
        """
        self.client.send(LabelReplacement(self.repository, number, list(labels)))

    def add_comment(self, number: int, post: GitHubPost) -> str:
        created = self.client.send(IssueComment(self.repository, number, post))
        return WebPage.from_json(created).page_url

    def set_description(self, number: int, body: str) -> None:
        """
        Rewrite a pull request's description and nothing else.

        :param number: The pull request to write.
        :param body: The new description.
        """
        self.client.send(PullRequestDescription(self.repository, number, body))

    def close_pull_request(self, number: int) -> None:
        """:param number: The pull request to close, as completed."""
        self.client.send(IssueClosing(self.repository, number, ClosingReason.COMPLETED))
