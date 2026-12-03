"""
Tests for basstler.plan.issue_work: an issue's brief since the last session, claiming
it, and listing the newest issues.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlencode

import pytest

from basstler.github.exceptions import MalformedIssueReferenceError
from basstler.github.issue import IssueAssignment, RecentIssues
from basstler.github.issue_reference import IssueReference
from basstler.github.pull_request_record import AccountField
from basstler.github.repository import Repository
from basstler.github.repository_access import (
    GitHubPath,
    GitHubRepository,
    ListingParameter,
)
from basstler.locations import PluginLocation
from basstler.personal_notes.progress_notes import ProgressNotesFile
from basstler.plan.exceptions import (
    IssueAssignedElsewhereError,
    IssueIsPullRequestError,
)
from basstler.plan.issue_work import IssueWork
from basstler.plan.item_bootstrap.documents import ProjectCheckout
from basstler.plan.locations import PlanProjectLocation

from basstler_testing.constants.notes import ScratchBranch
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.recorded_client import RecordedGitHubClient
from basstler_testing.scratch_repository import ScratchRepository

# %% the recorded issue

REPOSITORY = Repository("owner", "repo")
"""
The repository the recorded issue belongs to, which the checkout's ``origin`` names.
"""

ISSUE = IssueReference(REPOSITORY, 12)
"""
The recorded issue.
"""

CLAIMANT = "claimant"
"""
The login GitHub is reached as.
"""

BRANCH = "fix-notification-retry"
"""
The branch a session works on the issue in.
"""


def recorded(location: DatasetLocation) -> Any:
    """
    :param location: A recorded response.
    :return: It, parsed.
    """
    return json.loads(location.read_text(encoding="utf-8"))


def issue_assigned_to(*logins: str) -> dict[str, Any]:
    """
    :param logins: Whom the issue is assigned to.
    :return: The recorded issue, assigned to them alone.
    """
    return recorded(DatasetLocation.ISSUE_WORK_OPEN_ISSUE) | {
        "assignees": [{"login": login} for login in logins]
    }


def claiming_client(issue: dict[str, Any]) -> RecordedGitHubClient:
    """
    :param issue: How GitHub answers the read of the recorded issue's number.
    :return: GitHub answering with *issue*, reached as :data:`CLAIMANT`.
    """
    return RecordedGitHubClient(
        responses={
            f"/{REPOSITORY.issue_path(ISSUE.number)}": issue,
            GitHubPath.AUTHENTICATED_USER: {AccountField.LOGIN: CLAIMANT},
        }
    )


@pytest.fixture
def checkout(scratch_repository: ScratchRepository) -> ScratchRepository:
    """
    :return: A checkout whose ``origin`` names :data:`REPOSITORY`, on :data:`BRANCH`,
        with an empty notes branch.
    """
    scratch_repository.install_hook_scripts(
        PluginLocation.PERSONAL_NOTES_CONFIGURATION_SCRIPT.name
    )
    scratch_repository.add_remote("origin", f"{REPOSITORY.url}.git")
    scratch_repository.write("README.md", "scratch repo\n")
    scratch_repository.commit_everything("initial commit")
    scratch_repository.publish_notes_branch({"notes.md": "notes\n"})
    scratch_repository.resolve_notes_remote_to()
    scratch_repository.run_git("checkout", "--quiet", "-b", BRANCH)
    return scratch_repository


# %% claiming


def test_an_unassigned_issue_is_assigned_to_the_claimant(tmp_path):
    client = claiming_client(issue_assigned_to())

    claim = IssueWork(ProjectCheckout(tmp_path), client).claim(ISSUE)

    assert claim.newly_assigned
    assert client.writes == [IssueAssignment(REPOSITORY, ISSUE.number, [CLAIMANT])]


def test_an_issue_already_the_claimants_is_left_as_it_is(tmp_path):
    client = claiming_client(issue_assigned_to(CLAIMANT))

    claim = IssueWork(ProjectCheckout(tmp_path), client).claim(ISSUE)

    assert not claim.newly_assigned
    assert client.writes == []


def test_an_issue_someone_else_has_is_refused(tmp_path):
    client = claiming_client(issue_assigned_to(CLAIMANT, "maintainer"))

    with pytest.raises(IssueAssignedElsewhereError) as refusal:
        IssueWork(ProjectCheckout(tmp_path), client).claim(ISSUE)

    assert refusal.value.assignees == ("maintainer",)
    assert client.writes == []


def test_a_pull_request_is_not_claimed_as_an_issue(tmp_path):
    client = claiming_client(recorded(DatasetLocation.ISSUE_WORK_PULL_REQUEST))

    with pytest.raises(IssueIsPullRequestError):
        IssueWork(ProjectCheckout(tmp_path), client).claim(ISSUE)

    assert client.writes == []


# %% the brief


def briefing_client(since: datetime | None) -> RecordedGitHubClient:
    """
    :param since: The time the comments are expected to be read since.
    :return: GitHub answering the recorded issue, its timeline, and its comments when
        read since *since*.
    """
    page_size = {ListingParameter.PAGE_SIZE: GitHubRepository.page_size}
    since_filter = {ListingParameter.SINCE: since.isoformat()} if since else {}
    return RecordedGitHubClient(
        responses={
            f"/{REPOSITORY.issue_path(ISSUE.number)}": recorded(
                DatasetLocation.ISSUE_WORK_OPEN_ISSUE
            )
        },
        pages={
            f"/{REPOSITORY.issue_timeline_path(ISSUE.number)}?{urlencode(page_size)}": [
                recorded(DatasetLocation.ISSUE_WORK_TIMELINE)
            ],
            f"/{REPOSITORY.issue_comments_path(ISSUE.number)}?"
            f"{urlencode(page_size | since_filter)}": [
                recorded(DatasetLocation.ISSUE_WORK_COMMENTS)
            ],
        },
    )


def test_a_brief_reads_every_comment_of_a_branch_never_saved(checkout):
    work = IssueWork(ProjectCheckout(checkout.project_root), briefing_client(None))

    brief = work.brief(ISSUE, BRANCH)

    assert brief.last_session is None
    assert [comment.to_json() for comment in brief.comments] == recorded(
        DatasetLocation.ISSUE_WORK_COMMENTS
    )


def test_a_brief_reads_the_comments_since_the_branchs_progress_was_saved(checkout):
    note = (
        PurePosixPath(PlanProjectLocation.PULL_REQUEST_PROGRESS)
        / f"{BRANCH}{ProgressNotesFile.SUFFIX}"
    )
    checkout.update_notes_branch_file(note, "Plan\n")
    saved = datetime.fromisoformat(
        checkout.run_git(
            "log",
            "-1",
            "--format=%cI",
            ScratchBranch.PERSONAL_NOTES,
            cwd=checkout.notes_remote_path,
        ).stdout.strip()
    )
    work = IssueWork(ProjectCheckout(checkout.project_root), briefing_client(saved))

    brief = work.brief(ISSUE, BRANCH)

    assert brief.last_session == saved


def test_a_brief_names_the_open_pull_requests_mentioning_the_issue(checkout):
    work = IssueWork(ProjectCheckout(checkout.project_root), briefing_client(None))

    brief = work.brief(ISSUE, BRANCH)

    assert brief.mentioning_pull_requests == (IssueReference(REPOSITORY, 13),)


# %% the checkout's issues


def test_a_number_names_an_issue_of_the_checkouts_repository(checkout):
    work = IssueWork(ProjectCheckout(checkout.project_root), RecordedGitHubClient())

    assert work.reference("#12") == ISSUE


def test_text_naming_no_issue_is_refused(checkout):
    work = IssueWork(ProjectCheckout(checkout.project_root), RecordedGitHubClient())

    with pytest.raises(MalformedIssueReferenceError):
        work.reference("fix the retry")


def test_a_selection_lists_the_checkouts_issues_without_pull_requests(checkout):
    recent = RecentIssues(3, "reporter")
    payload = recorded(DatasetLocation.ISSUE_WORK_LISTING)
    listing = recent.listing(GitHubRepository.page_size)
    client = RecordedGitHubClient(
        responses={f"/{REPOSITORY.issues_path}?{listing.query}": payload}
    )
    work = IssueWork(ProjectCheckout(checkout.project_root), client)

    selection = work.selection(recent)

    assert [issue.number for issue in selection.issues] == [
        entry["number"] for entry in payload if "pull_request" not in entry
    ]
