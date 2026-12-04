"""
Tests for the post a plan's tracking issue is opened with, and for recording its number
in the manifest.
"""

from __future__ import annotations

import yaml

from basstler.plan.item_bootstrap.manifest_text import ManifestText
from basstler.plan.model import ManifestKey
from basstler.plan.tracking_issue import (
    TRACKING_ISSUE_TITLE_PREFIX,
    PlanTrackingIssue,
    PlanTrackingPost,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation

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
TRACKED_MANIFEST = TextFile(DatasetLocation.DIRECTORY / "bootstrap-plan.yaml").read()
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
