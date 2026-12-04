"""
A plan's tracking issue: the issue every structural change to the plan is announced on.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from basstler.github.client import GitHubClient
from basstler.github.issue import (
    MAXIMUM_ISSUES_PER_PAGE,
    Issue,
    IssueListing,
    IssueState,
    NewIssue,
)
from basstler.github.post import GitHubPost, PostSection
from basstler.github.repository import Repository
from basstler.github.tooling_labels import GitHubLabel
from basstler.plan.exceptions import TrackingIssueAlreadyRecordedError
from basstler.plan.item_bootstrap.documents import PlanDocuments, ProjectCheckout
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


class NewPlanTrackingIssue(NewIssue):
    """
    A plan's tracking issue to open, titled with the plan's id and labelled
    :attr:`GitHubLabel.PLAN_TRACKING`.
    """

    @classmethod
    def for_plan(
        cls, repository: Repository, plan_identifier: str, plan_page: str
    ) -> NewPlanTrackingIssue:
        """
        :param repository: The plan's default repository.
        :param plan_identifier: The plan's id.
        :param plan_page: The address of the plan's page on the plan site.
        :return: The plan's tracking issue, linking its page.
        """
        return cls(
            repository,
            f"{TRACKING_ISSUE_TITLE_PREFIX} {plan_identifier}",
            PlanTrackingPost(
                purpose=(
                    f"The coordination record of the plan `{plan_identifier}`: every "
                    "structural change to it is announced here. It is not a work item."
                ),
                plan_page=plan_page,
                proposing_a_change=(
                    "Ask a session to add, split, move or defer items. Once you "
                    "confirm the change, the session edits the plan and comments here "
                    "with what changed and why."
                ),
            ),
            [GitHubLabel.PLAN_TRACKING],
        )

    @property
    def open_issues_path(self) -> str:
        """
        The listing of every open tracking issue on :attr:`repository`.
        """
        listing = IssueListing(
            GitHubLabel.PLAN_TRACKING, IssueState.OPEN, per_page=MAXIMUM_ISSUES_PER_PAGE
        )
        return self.repository.issue_listing_path(listing.query)

    def existing_or_opened(self, github: GitHubClient) -> Issue:
        """
        :param github: Lists and opens the issue.
        :return: The open tracking issue titled as this one, opened when there is none.
        """
        listed = map(Issue.from_json, github.get_entries(self.open_issues_path))
        existing = next((issue for issue in listed if issue.title == self.title), None)
        if existing is not None:
            return existing
        return Issue.from_json(github.send(self))

    @classmethod
    def open_and_record(
        cls, plan_identifier: str, github: GitHubClient, project_root: Path
    ) -> Issue:
        """
        Open a plan's tracking issue, or take its open one, and record its number as the
        plan's ``tracking_issue`` on the personal-notes branch.

        :param plan_identifier: The plan's id.
        :param github: Lists and opens the issue.
        :param project_root: The repository to save the plan from.
        :raises TrackingIssueAlreadyRecordedError: If the plan already records one.
        :raises PlanPageUnavailableError: If the plan site has no page for the plan.
        :return: The recorded issue.
        """
        documents = PlanDocuments.load(plan_identifier, project_root)
        manifest = PlanManifest(documents.manifest)
        recorded = manifest.content.get(ManifestKey.TRACKING_ISSUE.key)
        if recorded is not None:
            raise TrackingIssueAlreadyRecordedError(
                plan_identifier=plan_identifier, tracking_issue=recorded
            )
        issue = cls.for_plan(
            manifest.default_repository,
            plan_identifier,
            ProjectCheckout(project_root).plan_page(plan_identifier),
        ).existing_or_opened(github)
        documents.save(
            ManifestText.from_text(documents.manifest_text).with_top_level_field(
                ManifestKey.TRACKING_ISSUE,
                issue.number,
                following=ManifestKey.DEFAULT_REPOSITORY,
            ),
            documents.roadmap_text,
            project_root,
        )
        return issue
