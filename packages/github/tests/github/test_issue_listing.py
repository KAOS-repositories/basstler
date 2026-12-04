"""
Tests for the query narrowing a listing of a repository's issues.
"""

from __future__ import annotations

from datetime import UTC, datetime

from basstler.github.issue import MAXIMUM_ISSUES_PER_PAGE, IssueListing, IssueState
from basstler.github.tooling_labels import GitHubLabel

# %% the query


def test_a_labelled_listing_names_its_label_and_state():
    """
    A listing by label lists a full page of the issues in its state.
    """
    listing = IssueListing(GitHubLabel.PLAN_TRACKING, IssueState.OPEN)

    assert listing.query == (
        f"labels={GitHubLabel.PLAN_TRACKING}&state=open"
        f"&per_page={MAXIMUM_ISSUES_PER_PAGE}"
    )


def test_a_listing_since_a_time_names_the_time_and_no_label():
    """
    A listing of every issue updated since a time carries no label filter.
    """
    listing = IssueListing(
        state=IssueState.ALL, since=datetime(2026, 8, 6, 12, 30, tzinfo=UTC)
    )

    assert listing.query == (
        f"state=all&per_page={MAXIMUM_ISSUES_PER_PAGE}"
        "&since=2026-08-06T12%3A30%3A00%2B00%3A00"
    )
