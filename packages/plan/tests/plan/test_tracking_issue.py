"""
Tests for the post a plan's tracking issue is opened with, and for recording its number
in the manifest.
"""

from __future__ import annotations

import json
from typing import Any

import yaml

from basstler.github.issue import NewIssue, TitledIssue
from basstler.github.repository import Repository
from basstler.github.tooling_labels import GitHubLabel

from basstler.plan.item_bootstrap.manifest_text import ManifestText
from basstler.plan.model import ManifestKey
from basstler.plan.tracking_issue import (
    TRACKING_ISSUE_TITLE_PREFIX,
    PlanTrackingIssue,
    PlanTrackingPost,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.issue_opening_client import IssueOpeningClient

# %% the issue's post

PLAN_IDENTIFIER = "a-plan"

PLAN_PAGE = "https://example.invalid/stack-board/an-owner/a-repository/a-plan/"
"""
The address of the plan's page the caller hands in.
"""

TRACKING_ISSUE = PlanTrackingIssue(plan_identifier=PLAN_IDENTIFIER, plan_page=PLAN_PAGE)


def test_the_post_reads_back_from_its_markdown():
    """
    The post renders to Markdown and parses back to the same post.
    """
    post = TRACKING_ISSUE.post

    assert PlanTrackingPost.from_markdown(post.markdown) == post


def test_the_post_links_the_plan_page():
    """
    The post carries the plan page it was given.
    """
    assert TRACKING_ISSUE.post.plan_page == PLAN_PAGE


def test_the_title_is_the_prefix_and_the_plan_id():
    """
    The title is the tracking prefix followed by the plan's id.
    """
    assert TRACKING_ISSUE.title.split() == [
        TRACKING_ISSUE_TITLE_PREFIX,
        PLAN_IDENTIFIER,
    ]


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


# %% finding or opening the issue

REPOSITORY = Repository(owner="an-owner", name="a-repository")

LISTED_PLAN_ISSUE = PlanTrackingIssue(plan_identifier="test-plan", plan_page=PLAN_PAGE)
"""
The tracking issue of the plan whose issue the recorded listing holds.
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
        pages={LISTED_PLAN_ISSUE.open_issues_path(REPOSITORY): [listed]},
    )


OPEN_ISSUES = json.loads(TextFile(DatasetLocation.PLAN_TRACKING_OPEN_ISSUES).read())


def test_an_open_issue_of_the_plan_is_taken_rather_than_a_second_opened():
    """
    A rerun after an opening whose save failed finds the issue it opened.
    """
    client = client_listing(OPEN_ISSUES)

    found = LISTED_PLAN_ISSUE.existing_or_opened(client, REPOSITORY)

    assert found == next(
        issue
        for issue in map(TitledIssue.from_json, OPEN_ISSUES)
        if issue.title == LISTED_PLAN_ISSUE.title
    )
    assert client.writes == []


def test_another_plan_issue_does_not_stop_the_opening():
    """
    With only other plans' tracking issues open, the plan's own is opened, labelled.
    """
    others = [
        entry
        for entry in OPEN_ISSUES
        if TitledIssue.from_json(entry).title != LISTED_PLAN_ISSUE.title
    ]
    client = client_listing(others)

    LISTED_PLAN_ISSUE.existing_or_opened(client, REPOSITORY)

    assert client.writes == [
        NewIssue(
            REPOSITORY,
            LISTED_PLAN_ISSUE.title,
            LISTED_PLAN_ISSUE.post,
            [GitHubLabel.PLAN_TRACKING],
        )
    ]
