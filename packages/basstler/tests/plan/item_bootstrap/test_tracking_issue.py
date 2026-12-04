"""
Tests for opening a plan's tracking issue and recording it on the notes branch.
"""

from __future__ import annotations

import json

import pytest
import yaml

from basstler.github.issue import Issue, NewIssue
from basstler.github.tooling_labels import GitHubLabel
from basstler.plan.exceptions import TrackingIssueAlreadyRecordedError
from basstler.plan.model import ManifestKey, PlanDocument, PlanManifest
from basstler.plan.tracking_issue import PlanTrackingIssue
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.issue_opening_client import IssueOpeningClient
from basstler_testing.scratch_repository import ScratchRepository
from .bootstrap_scenario import PLAN_IDENTIFIER, PLAN_MANIFEST, published_plan

# %% opening the issue

PLAN_PAGE = "https://example.invalid/stack-board/an-owner/a-repository/test-plan/"
"""
The address of the plan's page the caller hands in.
"""

TRACKING_ISSUE = PlanTrackingIssue(plan_identifier=PLAN_IDENTIFIER, plan_page=PLAN_PAGE)

PLAN_REPOSITORY = PlanManifest(yaml.safe_load(PLAN_MANIFEST)).default_repository
"""
The repository the fixture plan's issues are on.
"""

OPENED_ISSUE = json.loads(TextFile(DatasetLocation.PLAN_TRACKING_OPENED_ISSUE).read())
"""
The issue GitHub answers the opening with.
"""


def opening_client() -> IssueOpeningClient:
    """
    :return: A client answering the opening with :data:`OPENED_ISSUE`.
    """
    return IssueOpeningClient(
        opened_issue=OPENED_ISSUE,
        pages={TRACKING_ISSUE.open_issues_path(PLAN_REPOSITORY): [[]]},
    )


def test_opening_sends_the_post_to_the_plan_repository(
    untracked_plan_repository: ScratchRepository,
):
    """
    The issue is opened once, on the plan's default repository, from the post.
    """
    client = opening_client()

    TRACKING_ISSUE.open_and_record(client, untracked_plan_repository.project_root)

    assert client.writes == [
        NewIssue(
            PLAN_REPOSITORY,
            TRACKING_ISSUE.title,
            TRACKING_ISSUE.post,
            [GitHubLabel.PLAN_TRACKING],
        )
    ]


def test_opening_records_the_issue_number_on_the_notes_branch(
    untracked_plan_repository: ScratchRepository,
):
    """
    The opened issue's number is the plan's tracking issue on the notes branch.
    """
    opened = TRACKING_ISSUE.open_and_record(
        opening_client(), untracked_plan_repository.project_root
    )

    published = yaml.safe_load(
        published_plan(untracked_plan_repository)[PlanDocument.MANIFEST]
    )
    assert opened == Issue.from_json(OPENED_ISSUE)
    assert published[ManifestKey.TRACKING_ISSUE.key] == opened.number


def test_a_plan_with_a_tracking_issue_is_refused_before_anything_is_sent(
    bootstrap_repository: ScratchRepository,
):
    """
    A plan recording a tracking issue gets no second one.
    """
    client = opening_client()

    with pytest.raises(TrackingIssueAlreadyRecordedError):
        TRACKING_ISSUE.open_and_record(client, bootstrap_repository.project_root)

    assert client.writes == []
