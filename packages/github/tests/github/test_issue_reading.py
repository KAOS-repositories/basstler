"""
Tests for reading, listing and assigning a repository's issues through
:class:`basstler.github.repository_access.GitHubRepository`.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

import pytest

from basstler.github.issue import (
    IssueAssignment,
    IssueListing,
    IssueRecord,
    IssueState,
    RecentIssues,
)
from basstler.github.issue_reference import IssueReference
from basstler.github.repository import Repository
from basstler.github.repository_access import GitHubRepository, ListingParameter

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.recorded_client import RecordedGitHubClient

# %% a repository whose issues are recorded

REPOSITORY = Repository("owner", "repo")
"""
The repository the recorded issues belong to.
"""

ISSUE_NUMBER = 12
"""
The recorded issue's number.
"""

PAGE_SIZE = 5
"""
How many entries the repository asks for per page.
"""


def recorded(location: DatasetLocation) -> Any:
    """
    :param location: A recorded response.
    :return: It, parsed.
    """
    return json.loads(location.read_text(encoding="utf-8"))


def repository_answering(client: RecordedGitHubClient) -> GitHubRepository:
    """
    :param client: The recorded answers.
    :return: The recorded repository, read through *client*.
    """
    return GitHubRepository(REPOSITORY, client, page_size=PAGE_SIZE)


# %% one issue


def test_an_issue_is_read_with_its_title_author_assignees_and_state():
    payload = recorded(DatasetLocation.ISSUE_WORK_OPEN_ISSUE)
    client = RecordedGitHubClient(
        responses={f"/{REPOSITORY.issue_path(ISSUE_NUMBER)}": payload}
    )

    issue = repository_answering(client).issue(ISSUE_NUMBER)

    assert (
        issue.number,
        issue.title,
        issue.body,
        issue.author.login,
        issue.assignee_logins,
        issue.state,
        issue.is_pull_request,
    ) == (
        payload["number"],
        payload["title"],
        payload["body"],
        payload["user"]["login"],
        {assignee["login"] for assignee in payload["assignees"]},
        IssueState.OPEN,
        False,
    )


def test_a_pull_request_read_under_its_number_is_told_apart_from_an_issue():
    issue = IssueRecord.from_json(recorded(DatasetLocation.ISSUE_WORK_PULL_REQUEST))

    assert issue.is_pull_request


# %% what mentions an issue


def test_only_open_pull_requests_mentioning_an_issue_are_named_once_each():
    client = RecordedGitHubClient(
        pages={
            f"/{REPOSITORY.issue_timeline_path(ISSUE_NUMBER)}?{urlencode({ListingParameter.PAGE_SIZE: PAGE_SIZE})}": [
                recorded(DatasetLocation.ISSUE_WORK_TIMELINE)
            ]
        }
    )

    mentions = repository_answering(client).pull_requests_mentioning(ISSUE_NUMBER)

    assert mentions == [IssueReference(REPOSITORY, 13)]


# %% comments since a time


@pytest.mark.parametrize(
    ("since", "query"),
    [
        (None, {ListingParameter.PAGE_SIZE: PAGE_SIZE}),
        (
            datetime(2026, 12, 1, tzinfo=UTC),
            {
                ListingParameter.PAGE_SIZE: PAGE_SIZE,
                ListingParameter.SINCE: "2026-12-01T00:00:00+00:00",
            },
        ),
    ],
)
def test_comments_are_read_since_the_time_given(
    since: datetime | None, query: dict[str, Any]
):
    payload = recorded(DatasetLocation.ISSUE_WORK_COMMENTS)
    path = f"/{REPOSITORY.issue_comments_path(ISSUE_NUMBER)}?{urlencode(query)}"
    client = RecordedGitHubClient(pages={path: [payload]})

    comments = repository_answering(client).issue_comments_since(ISSUE_NUMBER, since)

    assert [comment.to_json() for comment in comments] == payload


# %% listing issues


@pytest.mark.parametrize(
    ("listing", "query"),
    [
        (IssueListing(), "state=open"),
        (IssueListing(labels="bug"), "labels=bug&state=open"),
        (
            RecentIssues(3, "reporter").listing(5),
            "state=open&per_page=5&creator=reporter&sort=created&direction=desc",
        ),
    ],
)
def test_a_listing_query_names_only_the_filters_that_are_set(
    listing: IssueListing, query: str
):
    assert listing.query == query


@pytest.mark.parametrize("count", [1, 3])
def test_recent_issues_are_the_newest_issues_up_to_the_count(count: int):
    recent = RecentIssues(count, "reporter")
    payload = recorded(DatasetLocation.ISSUE_WORK_LISTING)
    client = RecordedGitHubClient(
        responses={
            f"/{REPOSITORY.issues_path}?{recent.listing(PAGE_SIZE).query}": payload
        }
    )

    issues = repository_answering(client).recent_issues(recent)

    assert [issue.number for issue in issues] == [
        entry["number"] for entry in payload if "pull_request" not in entry
    ][:count]


# %% assigning an issue


def test_assigning_an_issue_adds_the_login_to_its_assignees():
    client = RecordedGitHubClient()

    repository_answering(client).assign_issue(ISSUE_NUMBER, "maintainer")

    assert client.writes == [IssueAssignment(REPOSITORY, ISSUE_NUMBER, ["maintainer"])]
