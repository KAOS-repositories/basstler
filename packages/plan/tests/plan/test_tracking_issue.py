"""
Tests for a plan's tracking issue - its title, label and post, finding or opening it - and
for recording its number in the manifest.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
import yaml

from basstler.github.issue import Issue
from basstler.github.repository import Repository
from basstler.github.tooling_labels import GitHubLabel
from basstler.plan.item_bootstrap.exceptions import TopLevelKeyMissingError
from basstler.plan.item_bootstrap.manifest_text import ManifestText
from basstler.plan.model import ManifestKey
from basstler.plan.tracking_issue import (
    NewPlanTrackingIssue,
    PlanTrackingPost,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.issue_opening_client import IssueOpeningClient

# %% the issue to open

REPOSITORY = Repository(owner="an-owner", name="a-repository")
"""
The plan's default repository.
"""

PLAN_IDENTIFIER = "test-plan"
"""
The plan whose tracking issue the recorded listing holds.
"""

PLAN_PAGE = "https://example.invalid/stack-board/an-owner/a-repository/test-plan/"
"""
The address of the plan's page on the plan site.
"""

TRACKING_ISSUE = NewPlanTrackingIssue.for_plan(REPOSITORY, PLAN_IDENTIFIER, PLAN_PAGE)
"""
The plan's tracking issue, not yet opened.
"""


def test_the_post_reads_back_from_its_markdown():
    """
    The post renders to Markdown and parses back to the same post.
    """
    post = TRACKING_ISSUE.body

    assert PlanTrackingPost.from_markdown(post.markdown) == post


def test_the_post_links_the_plan_address():
    """
    The post carries the address of the plan it was given.
    """
    assert TRACKING_ISSUE.body.plan_address == PLAN_PAGE


def test_the_title_is_the_bracketed_label_and_the_plan_id():
    """
    The title is the tracking label in brackets followed by the plan's id.
    """
    assert TRACKING_ISSUE.title.split() == [
        f"[{GitHubLabel.PLAN_TRACKING}]",
        PLAN_IDENTIFIER,
    ]


def test_the_issue_carries_the_tracking_label():
    """
    The issue is labelled so the listing finds it again.
    """
    assert TRACKING_ISSUE.labels == [GitHubLabel.PLAN_TRACKING]


# %% finding or opening the issue

OPEN_ISSUES = json.loads(TextFile(DatasetLocation.PLAN_TRACKING_OPEN_ISSUES).read())
"""
The open tracking issues of two plans, one of them :data:`PLAN_IDENTIFIER`.
"""


def client_listing(listed: list[Any]) -> IssueOpeningClient:
    """
    :param listed: The open tracking issues the listing answers with.
    :return: A client listing them and answering an opening with the recorded issue.
    """
    return IssueOpeningClient(
        opened_issue=json.loads(
            TextFile(DatasetLocation.PLAN_TRACKING_OPENED_ISSUE).read()
        ),
        pages={TRACKING_ISSUE.open_issues_path: [listed]},
    )


def test_an_open_issue_of_the_plan_is_taken_rather_than_a_second_opened():
    """
    A rerun after an opening whose save failed finds the issue it opened.
    """
    client = client_listing(OPEN_ISSUES)

    found = TRACKING_ISSUE.existing_or_opened(client)

    assert found == next(
        issue
        for issue in map(Issue.from_json, OPEN_ISSUES)
        if issue.title == TRACKING_ISSUE.title
    )
    assert client.writes == []


def test_another_plan_issue_does_not_stop_the_opening():
    """
    With only other plans' tracking issues open, the plan's own is opened.
    """
    others = [
        entry
        for entry in OPEN_ISSUES
        if Issue.from_json(entry).title != TRACKING_ISSUE.title
    ]
    client = client_listing(others)

    TRACKING_ISSUE.existing_or_opened(client)

    assert client.writes == [TRACKING_ISSUE]


# %% setting a top-level field

UNTRACKED_MANIFEST = TextFile(DatasetLocation.PLAN).read()
"""
A manifest with no tracking issue.
"""

TRACKED_MANIFEST = TextFile(DatasetLocation.BOOTSTRAP_PLAN).read()
"""
A manifest that records a tracking issue.
"""

ISSUE_NUMBER = 412
"""
The tracking issue number each test records.
"""


def test_an_unset_field_is_inserted_after_the_key_it_follows():
    """
    A key the manifest lacks lands right after the key it is to follow.
    """
    patched = ManifestText.from_text(UNTRACKED_MANIFEST).with_top_level_field(
        ManifestKey.TRACKING_ISSUE,
        ISSUE_NUMBER,
        following=ManifestKey.DEFAULT_REPOSITORY,
    )

    keys = list(yaml.safe_load(patched))
    assert keys[keys.index(ManifestKey.DEFAULT_REPOSITORY.key) + 1] == (
        ManifestKey.TRACKING_ISSUE.key
    )


def test_an_unset_field_leaves_every_other_line_as_it_was():
    """
    Inserting a key adds its one line and changes no other.
    """
    patched = ManifestText.from_text(UNTRACKED_MANIFEST).with_top_level_field(
        ManifestKey.TRACKING_ISSUE,
        ISSUE_NUMBER,
        following=ManifestKey.DEFAULT_REPOSITORY,
    )

    inserted = ManifestKey.TRACKING_ISSUE.render_scalar(ISSUE_NUMBER)
    remaining = patched.split("\n")
    remaining.remove(inserted)
    assert remaining == UNTRACKED_MANIFEST.split("\n")


def test_a_set_field_is_replaced_rather_than_repeated():
    """
    A key the manifest sets gets the new value on its one line.
    """
    patched = ManifestText.from_text(TRACKED_MANIFEST).with_top_level_field(
        ManifestKey.TRACKING_ISSUE,
        ISSUE_NUMBER,
        following=ManifestKey.DEFAULT_REPOSITORY,
    )

    assert yaml.safe_load(patched)[ManifestKey.TRACKING_ISSUE.key] == ISSUE_NUMBER
    assert patched.count(f"{ManifestKey.TRACKING_ISSUE.key}:") == 1


def test_a_missing_key_to_follow_is_named():
    """
    A manifest without the key the new line is to follow is refused, naming that key.
    """
    untracked = ManifestText.from_text(UNTRACKED_MANIFEST)
    without_repository = ManifestText.from_text(
        untracked.with_lines_replaced(
            untracked.top_level_section(ManifestKey.DEFAULT_REPOSITORY.key), []
        )
    )

    with pytest.raises(TopLevelKeyMissingError) as refusal:
        without_repository.with_top_level_field(
            ManifestKey.TRACKING_ISSUE,
            ISSUE_NUMBER,
            following=ManifestKey.DEFAULT_REPOSITORY,
        )

    assert refusal.value.missing_key is ManifestKey.DEFAULT_REPOSITORY
