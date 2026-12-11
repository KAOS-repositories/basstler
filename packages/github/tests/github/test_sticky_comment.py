"""
Tests for the one comment of a post kind on a pull request: posted once, then edited in
place.
"""

from __future__ import annotations

from typing import Any

from basstler.github.issue import IssueComment, IssueCommentEdit
from basstler.github.repository import PullRequestReference, Repository
from basstler.github.sticky_comment import StickyComment

from basstler_testing.github.posts import OtherKindPost, SummaryAndDetailsPost
from basstler_testing.github.recorded_client import RecordedGitHubClient

REPOSITORY = Repository("example-owner", "example-repo")

PULL_REQUEST_NUMBER = 12
"""
The pull request the comment is on.
"""

STICKY = StickyComment(
    PullRequestReference(REPOSITORY, PULL_REQUEST_NUMBER), SummaryAndDetailsPost
)

POST = SummaryAndDetailsPost(summary="The upstream checks passed.")
"""
What the comment is published with.
"""

# %% the pull request's comments


def listed_comment(identifier: int, body: str) -> dict[str, Any]:
    """:return: A comment as GitHub's comment listing describes it."""
    return {
        "id": identifier,
        "body": body,
        "updated_at": "2026-12-05T10:00:00Z",
        "html_url": f"{REPOSITORY.url}/pull/{PULL_REQUEST_NUMBER}#issuecomment-{identifier}",
    }


def commented(*comments: dict[str, Any]) -> RecordedGitHubClient:
    """:return: A client listing *comments* on the pull request, on one page."""
    return RecordedGitHubClient(
        pages={REPOSITORY.issue_comments_path(PULL_REQUEST_NUMBER): [list(comments)]}
    )


EARLIER_POST = listed_comment(
    41, SummaryAndDetailsPost(summary="The upstream checks failed.").markdown
)
"""
The comment an earlier publication left.
"""

OTHER_KIND = listed_comment(40, OtherKindPost(summary="Unrelated").markdown)
"""
A comment holding another kind of post.
"""


# %% finding it


def test_the_comment_found_is_the_one_holding_the_post_kind():
    found = STICKY.find(commented(OTHER_KIND, EARLIER_POST))

    assert found.identifier == EARLIER_POST["id"]


def test_without_a_comment_of_the_kind_none_is_found():
    assert STICKY.find(commented(OTHER_KIND)) is None


# %% publishing it


def test_the_first_publication_posts_a_comment():
    client = commented(OTHER_KIND)

    STICKY.publish(client, POST)

    assert client.writes == [IssueComment(REPOSITORY, PULL_REQUEST_NUMBER, POST)]


def test_a_later_publication_edits_the_comment_in_place():
    client = commented(OTHER_KIND, EARLIER_POST)

    STICKY.publish(client, POST)

    assert client.writes == [IssueCommentEdit(REPOSITORY, EARLIER_POST["id"], POST)]
