"""
Tests for :mod:`basstler.plan_site.session_links`: the links of a session's plans and
pull requests, shown as each of its turns ends.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import yaml

from basstler.git.commands import GitCommandRunner
from basstler.github.rest_models import RestPullRequestSummary
from basstler.locations import ProjectLocation
from basstler.plan.model import PlanDocument
from basstler.plan_site.locations import SiteProjectLocation
from basstler.shell_configuration import FetchedBranchReference
from basstler.github.repository import Repository
from basstler.plan.structure import Plan
from basstler.plan_site.hub import PlanHub, SiteAddress
from basstler.plan_site.session_links import (
    BranchWithoutPullRequest,
    BranchWork,
    GitHubBranchWork,
    PlanLinks,
    SessionLinks,
    WorkedPullRequest,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.recorded_client import RecordedGitHubClient

# %% a session's checkout

SESSION_ID = "8aae2504-28bd-4b16-8d84-6c06de90c974"
"""
The session whose turns end in the tests.
"""

REPOSITORY = Repository("owner", "repo")
"""
The repository the session works in, whose notes hold its plan.
"""

SITE_URL = "https://plans.example/"
"""
The plan site the notes' hub file names.
"""

PLAN = Plan(
    id="a-plan",
    title="A plan",
    description="",
    default_repository=REPOSITORY.full_name,
    waves=[],
    tracks=[],
    items=[],
    tracking_issue=7,
)
"""
The plan tracking two of the session's branches.
"""

PLAN_LINKS = PlanLinks.of_plan(
    PLAN, PlanHub(registry=REPOSITORY.full_name, site_url=SITE_URL), REPOSITORY
)
"""
Where :data:`PLAN` is shown.
"""


def worked(number: int, branch: str, plan: PlanLinks | None) -> WorkedPullRequest:
    """
    :param number: The pull request's number.
    :param branch: The branch it is opened from.
    :param plan: The links of the plan tracking the branch, ``None`` for none.
    :return: The pull request, its item's card named by the branch.
    """
    return WorkedPullRequest(
        number=number,
        page_url=REPOSITORY.pull_request_url(number),
        title=f"Work on {branch}",
        branch=branch,
        plan=plan,
        item_page_url=(
            SiteAddress(SITE_URL).item_url(REPOSITORY, PLAN.id, branch)
            if plan is not None
            else None
        ),
    )


PULL_REQUESTS = (
    worked(1, "first", PLAN_LINKS),
    worked(2, "second", PLAN_LINKS),
    worked(3, "untracked", None),
)
"""
The pull request open from each branch with one, in the order the session works on them.
"""

UNREACHABLE_BRANCH = "unreachable"
"""
A branch whose lookup gets no answer from GitHub.
"""


@dataclass
class RecordedBranchWork(BranchWork):
    """
    Answers each branch's pull request from :data:`PULL_REQUESTS`, that a branch has
    none, or no answer for :data:`UNREACHABLE_BRANCH`, noting each lookup.
    """

    looked_up: list[str] = field(default_factory=list)
    """
    Every branch asked for, in order.
    """

    def pull_request_of(
        self, branch: str
    ) -> WorkedPullRequest | BranchWithoutPullRequest | None:
        self.looked_up.append(branch)
        if branch == UNREACHABLE_BRANCH:
            return None
        return next(
            (
                pull_request
                for pull_request in PULL_REQUESTS
                if pull_request.branch == branch
            ),
            BranchWithoutPullRequest(branch),
        )


@pytest.fixture
def checkout(tmp_path: Path) -> GitCommandRunner:
    """
    :return: A fresh clone the session works in.
    """
    git = GitCommandRunner(tmp_path)
    git.run("init", "--quiet")
    return git


def end_turn_on(
    git: GitCommandRunner, branch: str, branch_work: BranchWork
) -> str | None:
    """
    :param git: The session's checkout.
    :param branch: The branch checked out as the turn ends.
    :param branch_work: What finds the branch's pull request.
    :return: What the turn's end shows.
    """
    git.run("checkout", "--quiet", "-B", branch)
    return SessionLinks(git, SESSION_ID, branch_work).describe()


# %% what is shown


def test_a_session_shows_its_plans_once_and_every_pull_request(
    checkout: GitCommandRunner,
):
    """
    After three branches, two of one plan, the plan's links are shown once, then every
    pull request in the order it was worked on.
    """
    branch_work = RecordedBranchWork()
    for pull_request in PULL_REQUESTS:
        shown = end_turn_on(checkout, pull_request.branch, branch_work)

    assert shown == TextFile(DatasetLocation.SESSION_LINKS_SHOWN).read().strip()


def test_a_branch_without_a_pull_request_is_looked_up_once(
    checkout: GitCommandRunner,
):
    """
    GitHub's answer that a branch has no pull request is kept for the session.
    """
    branch_work = RecordedBranchWork()
    end_turn_on(checkout, "no-pull-request", branch_work)
    end_turn_on(checkout, "no-pull-request", branch_work)

    assert branch_work.looked_up == ["no-pull-request"]


def test_a_lookup_without_an_answer_is_asked_again(checkout: GitCommandRunner):
    """
    A branch GitHub did not answer for is looked up again at the next turn's end.
    """
    branch_work = RecordedBranchWork()
    end_turn_on(checkout, UNREACHABLE_BRANCH, branch_work)
    end_turn_on(checkout, UNREACHABLE_BRANCH, branch_work)

    assert branch_work.looked_up == [UNREACHABLE_BRANCH, UNREACHABLE_BRANCH]


def test_a_session_without_a_pull_request_shows_nothing(checkout: GitCommandRunner):
    """
    A branch with no open pull request leaves nothing to show.
    """
    assert end_turn_on(checkout, "no-pull-request", RecordedBranchWork()) is None


def test_a_recorded_branch_is_not_looked_up_again(checkout: GitCommandRunner):
    """
    Each branch's pull request is read once a session.
    """
    branch_work = RecordedBranchWork()
    end_turn_on(checkout, "first", branch_work)
    end_turn_on(checkout, "first", branch_work)

    assert branch_work.looked_up == ["first"]


def test_another_session_shows_only_its_own_work(checkout: GitCommandRunner):
    """
    A session's record is its own: another session on a branch without a pull request
    shows nothing.
    """
    end_turn_on(checkout, "first", RecordedBranchWork())
    checkout.run("checkout", "--quiet", "-B", "no-pull-request")

    shown = SessionLinks(checkout, "another-session", RecordedBranchWork()).describe()

    assert shown is None


# %% a plan's links


def test_a_plan_without_a_site_has_no_page():
    """
    A notes branch without a hub file has no plan site to link.
    """
    assert PlanLinks.of_plan(PLAN, None, REPOSITORY).page_url is None


def test_a_plan_s_page_is_on_its_notes_repository_s_site():
    """
    The page is the plan's address on the site the hub file names.
    """
    assert PLAN_LINKS.page_url == SiteAddress(SITE_URL).plan_url(REPOSITORY, PLAN.id)


def test_a_plan_links_its_tracking_issue():
    """
    The tracking issue is on the plan's default repository.
    """
    assert PLAN_LINKS.tracking_issue_url == REPOSITORY.issue_url(PLAN.tracking_issue)


# %% reading a branch's pull request and plan

SESSION_REPOSITORY = Repository("example", "project")
"""
The repository the recorded session pull request is opened on.
"""

SESSION_BRANCH = "claude/session-work"
"""
The branch the recorded session pull request is opened from.
"""


@pytest.fixture
def github_checkout(checkout: GitCommandRunner) -> GitCommandRunner:
    """
    :return: A clone whose ``origin``, which also holds its notes, is
        :data:`SESSION_REPOSITORY` on GitHub.
    """
    checkout.run("remote", "add", "origin", SESSION_REPOSITORY.clone_url_under())
    checkout.run("config", "user.name", "t")
    checkout.run("config", "user.email", "t@t")
    return checkout


def fetch_notes(git: GitCommandRunner) -> Plan:
    """
    Stand a fetched notes branch in for the session start's: its branch index names
    :data:`SESSION_BRANCH` for the recorded plan, and its hub file names a site.

    :return: The recorded plan.
    """
    manifest = TextFile(DatasetLocation.SESSION_LINKS_PLAN).read()
    plan = Plan.from_mapping(yaml.safe_load(manifest))
    hub = PlanHub(registry=SESSION_REPOSITORY.full_name, site_url=SITE_URL)
    commit = git.commit_files(
        None,
        {
            ProjectLocation.PLAN_BRANCH_INDEX.as_posix(): f"{SESSION_BRANCH}\t{plan.id}",
            PlanDocument.MANIFEST.path_within_notes_branch(plan.id): manifest,
            SiteProjectLocation.PLAN_HUB.as_posix(): hub.to_text(),
        },
        "notes",
    )
    git.run("update-ref", FetchedBranchReference.PERSONAL_NOTES, commit)
    return plan


def listing_the_session_pull_request() -> RecordedGitHubClient:
    """
    :return: A client listing the recorded pull request as open from
        :data:`SESSION_BRANCH`.
    """
    return RecordedGitHubClient(
        responses={
            SESSION_REPOSITORY.open_pull_requests_from_branch_path(SESSION_BRANCH): [
                json.loads(TextFile(DatasetLocation.SESSION_PULL_REQUEST).read())
            ]
        }
    )


def test_a_tracked_branch_s_pull_request_links_its_plan_and_item(
    github_checkout: GitCommandRunner,
):
    """
    The pull request carries its plan's links and its item's card, read off the notes
    branch the session fetched.
    """
    plan = fetch_notes(github_checkout)
    hub = PlanHub(registry=SESSION_REPOSITORY.full_name, site_url=SITE_URL)
    branch_work = GitHubBranchWork(github_checkout, listing_the_session_pull_request())

    found = branch_work.pull_request_of(SESSION_BRANCH)

    summary = RestPullRequestSummary.from_json(
        json.loads(TextFile(DatasetLocation.SESSION_PULL_REQUEST).read())
    )
    assert found == WorkedPullRequest(
        number=summary.number,
        page_url=summary.page_url,
        title=summary.title,
        branch=SESSION_BRANCH,
        plan=PlanLinks.of_plan(plan, hub, SESSION_REPOSITORY),
        item_page_url=SiteAddress(SITE_URL).item_url(
            SESSION_REPOSITORY, plan.id, plan.items[0].identifier
        ),
    )


def test_a_pull_request_without_fetched_notes_has_no_plan_links(
    github_checkout: GitCommandRunner,
):
    """
    Without a fetched notes branch, the pull request is shown on its own.
    """
    branch_work = GitHubBranchWork(github_checkout, listing_the_session_pull_request())

    found = branch_work.pull_request_of(SESSION_BRANCH)

    assert (found.plan, found.item_page_url) == (None, None)


def test_a_branch_github_lists_no_pull_request_for_is_answered_so(
    github_checkout: GitCommandRunner,
):
    """
    An empty listing is GitHub's answer that the branch has no pull request.
    """
    github = RecordedGitHubClient(
        responses={
            SESSION_REPOSITORY.open_pull_requests_from_branch_path(SESSION_BRANCH): []
        }
    )

    found = GitHubBranchWork(github_checkout, github).pull_request_of(SESSION_BRANCH)

    assert found == BranchWithoutPullRequest(SESSION_BRANCH)


def test_a_lookup_github_does_not_answer_has_no_answer(
    github_checkout: GitCommandRunner,
):
    """
    A refused or unanswered listing, as without a credential or offline, answers
    nothing.
    """
    github = RecordedGitHubClient()

    assert (
        GitHubBranchWork(github_checkout, github).pull_request_of(SESSION_BRANCH)
        is None
    )


def test_a_checkout_not_on_github_looks_nothing_up(checkout: GitCommandRunner):
    """
    Without a GitHub ``origin``, no pull request is looked up.
    """
    github = listing_the_session_pull_request()

    found = GitHubBranchWork(checkout, github).pull_request_of(SESSION_BRANCH)

    assert (found, github.reads) == (None, [])
