"""
A plan's tracking issue: the issue every structural change to the plan is announced on.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from basstler.github.client import GitHubWriter
from basstler.github.issue import Issue, NewIssue
from basstler.github.post import GitHubPost, PostSection
from basstler.plan.exceptions import TrackingIssueAlreadyRecordedError
from basstler.plan.item_bootstrap.documents import PlanDocuments
from basstler.plan.item_bootstrap.manifest_text import ManifestText
from basstler.plan.model import ManifestKey, PlanManifest

TRACKING_ISSUE_TITLE_PREFIX = "[plan-tracking]"
"""
The word a tracking issue's title opens with, before the plan's id.
"""

# %% the post


class PlanTrackingPost(GitHubPost):
    """
    The body a plan's tracking issue is opened with.
    """

    purpose: Annotated[str, PostSection("Purpose")]
    """
    What the issue is for.
    """

    plan_page: Annotated[str, PostSection("Plan page")]
    """
    The address of the plan's page on the plan site.
    """

    proposing_a_change: Annotated[str, PostSection("Proposing a change")]
    """
    How a structural change to the plan is made and announced.
    """


# %% opening the issue


@dataclass(frozen=True)
class PlanTrackingIssue:
    """
    The tracking issue a plan is given, opened on the plan's default repository.
    """

    plan_identifier: str
    """
    The plan's id.
    """

    plan_page: str
    """
    The address of the plan's page on the plan site.
    """

    @property
    def title(self) -> str:
        """
        The issue's title, which names the plan.
        """
        return f"{TRACKING_ISSUE_TITLE_PREFIX} {self.plan_identifier}"

    @property
    def post(self) -> PlanTrackingPost:
        """
        The body the issue is opened with.
        """
        return PlanTrackingPost(
            purpose=(
                f"The coordination record of the plan `{self.plan_identifier}`: every "
                "structural change to it is announced here. It is not a work item."
            ),
            plan_page=self.plan_page,
            proposing_a_change=(
                "Ask a session to add, split, move or defer items. Once you confirm "
                "the change, the session edits the plan and comments here with what "
                "changed and why."
            ),
        )

    def open_and_record(self, github: GitHubWriter, project_root: Path) -> Issue:
        """
        Open the issue and record its number as the plan's ``tracking_issue`` on the
        personal-notes branch.

        :param github: Opens the issue.
        :param project_root: The repository to save the plan from.
        :raises TrackingIssueAlreadyRecordedError: If the plan already records one,
            before anything is opened.
        :return: The opened issue.
        """
        documents = PlanDocuments.load(self.plan_identifier, project_root)
        manifest = PlanManifest(documents.manifest)
        recorded = manifest.content.get(ManifestKey.TRACKING_ISSUE.key)
        if recorded is not None:
            raise TrackingIssueAlreadyRecordedError(
                plan_identifier=self.plan_identifier, tracking_issue=recorded
            )
        opened = Issue.from_json(
            github.send(
                NewIssue(manifest.default_repository, self.title, self.post, [])
            )
        )
        documents.save(
            ManifestText.from_text(documents.manifest_text).with_top_level_field(
                ManifestKey.TRACKING_ISSUE,
                opened.number,
                following=ManifestKey.DEFAULT_REPOSITORY,
            ),
            documents.roadmap_text,
            project_root,
        )
        return opened
