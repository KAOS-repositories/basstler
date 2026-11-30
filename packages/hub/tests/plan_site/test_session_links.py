"""
Tests for :mod:`basstler.plan_site.session_links`: the links of a session's plans and
pull requests, shown as each of its turns ends.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest

from basstler.git.commands import GitCommandRunner
from basstler.github.repository import Repository
from basstler.plan.structure import Plan
from basstler.plan_site.hub import PlanHub, SiteAddress
from basstler.plan_site.session_links import (
    BranchWork,
    PlanLinks,
    SessionLinks,
    WorkedPullRequest,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation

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


@dataclass
class RecordedBranchWork(BranchWork):
    """
    Answers each branch's pull request from :data:`PULL_REQUESTS`, noting each lookup.
    """

    looked_up: list[str] = field(default_factory=list)
    """
    Every branch asked for, in order.
    """

    def pull_request_of(self, branch: str) -> WorkedPullRequest | None:
        self.looked_up.append(branch)
        return next(
            (
                pull_request
                for pull_request in PULL_REQUESTS
                if pull_request.branch == branch
            ),
            None,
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
