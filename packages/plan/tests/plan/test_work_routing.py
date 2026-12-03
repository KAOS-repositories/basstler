"""
Tests for basstler.plan.work_routing: which skill works on a target, decided from the
notes branch and GitHub alone.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Any
from urllib.parse import urlencode

import pytest

from basstler.github.issue import IssueState, RecentIssues
from basstler.github.issue_reference import IssueReference
from basstler.github.pull_request_state import PullRequestRecord, PullRequestState
from basstler.github.repository import PullRequestReference, Repository
from basstler.github.repository_access import GitHubRepository, ListingParameter
from basstler.locations import PluginLocation
from basstler.plan.contribution import (
    IssueKickoffSkill,
    IssuePromptsSkill,
    IssueResolveSkill,
    PlanItemKickoffSkill,
    PlanItemResolveSkill,
    PullRequestKickoffSkill,
    PullRequestResolveSkill,
)
from basstler.plan.exceptions import TargetBesideIssueListingError
from basstler.plan.item_mode import ExecutionMode
from basstler.plan.model import ManifestKey, PlanDocument, PlanManifest
from basstler.plan.work_routing import (
    DescriptionTarget,
    IssueListingTarget,
    IssuePromptsOption,
    NumberedTarget,
    PlanItemTarget,
    RunOptions,
    WorkRecords,
    WorkRequest,
    WorkRoutingExitCode,
    WorkRoutingOption,
    WorkSituation,
    WorkTarget,
    route,
)
from basstler.playbook.skill import Skill
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.pull_request_api import refusal
from basstler_testing.github.recorded_client import RecordedGitHubClient
from basstler_testing.recorded_pull_requests import RecordedPullRequestSource
from basstler_testing.scratch_repository import ScratchRepository

# %% the routed plan

ROUTED_MANIFEST = PlanManifest.from_file(DatasetLocation.WORK_ROUTING_PLAN)
"""
The plan whose items are routed, one in each situation.
"""

PLAN_REPOSITORY = Repository.parse(
    ROUTED_MANIFEST.content[ManifestKey.DEFAULT_REPOSITORY.key]
)
"""
The repository the plan's items are developed in.
"""

UNREADABLE_REPOSITORY = Repository.parse(
    ROUTED_MANIFEST.item_named("unreadable-pull-request").content[
        ManifestKey.REPOSITORY.key
    ]
)
"""
The repository the token is refused, which one item's pull request is opened on.
"""


def item_pull_request(item_identifier: str) -> PullRequestReference:
    """
    :param item_identifier: An item of the routed plan that records a pull request.
    :return: That pull request.
    """
    item = ROUTED_MANIFEST.item_named(item_identifier)
    return PullRequestReference(
        ROUTED_MANIFEST.repository_of(item), item.pull_request_number
    )


class UntrackedPullRequest:
    """
    Pull requests of the plan's repository that no item records.
    """

    OPEN = IssueReference(PLAN_REPOSITORY, 31)
    """
    Still open.
    """

    MERGED = IssueReference(PLAN_REPOSITORY, 32)
    """
    Merged.
    """

    CLOSED = IssueReference(PLAN_REPOSITORY, 33)
    """
    Closed without merging.
    """

    UNREADABLE = IssueReference(UNREADABLE_REPOSITORY, 35)
    """
    On the repository the token is refused.
    """


class UntrackedIssue:
    """
    Issues of the plan's repository that no item records.
    """

    NOT_STARTED = IssueReference(PLAN_REPOSITORY, 41)
    """
    Open, and no open pull request mentions it.
    """

    UNDERWAY = IssueReference(PLAN_REPOSITORY, 42)
    """
    Open, and an open pull request mentions it.
    """

    CLOSED = IssueReference(PLAN_REPOSITORY, 43)
    """
    Closed.
    """


MISSING_NUMBER = IssueReference(PLAN_REPOSITORY, 34)
"""
A number the repository has neither an issue nor a pull request of.
"""

BRIEFED_ITEM = ROUTED_MANIFEST.item_named("issue-briefed")
"""
The item an issue briefs.
"""


def issue_payload(reference: IssueReference, state: IssueState) -> dict[str, Any]:
    """
    :param reference: An issue.
    :param state: The state it is in.
    :return: The recorded issue, renumbered as *reference* and set to *state*.
    """
    recorded = json.loads(
        DatasetLocation.ISSUE_WORK_OPEN_ISSUE.read_text(encoding="utf-8")
    )
    return recorded | {"number": reference.number, "state": state.value}


def timeline_path(reference: IssueReference) -> str:
    """
    :param reference: An issue.
    :return: The path routing lists its timeline at.
    """
    query = urlencode({ListingParameter.PAGE_SIZE: GitHubRepository.page_size})
    return f"/{reference.repository.issue_timeline_path(reference.number)}?{query}"


def issue_client() -> RecordedGitHubClient:
    """
    :return: GitHub answering for the untracked issues, and refusing every other number
        as one it has no issue of.
    """
    return RecordedGitHubClient(
        responses={
            f"/{issue.repository.issue_path(issue.number)}": issue_payload(issue, state)
            for issue, state in (
                (UntrackedIssue.NOT_STARTED, IssueState.OPEN),
                (UntrackedIssue.UNDERWAY, IssueState.OPEN),
                (UntrackedIssue.CLOSED, IssueState.CLOSED),
            )
        },
        pages={
            timeline_path(UntrackedIssue.NOT_STARTED): [[]],
            timeline_path(UntrackedIssue.UNDERWAY): [
                json.loads(
                    DatasetLocation.ISSUE_WORK_TIMELINE.read_text(encoding="utf-8")
                )
            ],
        },
    )


MERGE_TIME = datetime(2026, 1, 1, tzinfo=UTC)
"""
When every merged pull request merged.
"""


@pytest.fixture
def records(scratch_repository: ScratchRepository) -> WorkRecords:
    """
    :return: A notes branch carrying the routed plan, and the live state of its pull
        requests and of the untracked pull requests and issues.
    """
    scratch_repository.install_hook_scripts(
        PluginLocation.PERSONAL_NOTES_CONFIGURATION_SCRIPT.name
    )
    scratch_repository.write("README.md", "scratch repo\n")
    scratch_repository.commit_everything("initial commit")
    scratch_repository.publish_notes_branch(
        {
            PlanDocument.MANIFEST.path_within_notes_branch(
                ROUTED_MANIFEST.identifier
            ): DatasetLocation.WORK_ROUTING_PLAN.read_text(encoding="utf-8"),
            PlanDocument.ROADMAP.path_within_notes_branch(
                ROUTED_MANIFEST.identifier
            ): DatasetLocation.WORK_ROUTING_ROADMAP.read_text(encoding="utf-8"),
        }
    )
    scratch_repository.resolve_notes_remote_to()
    merged = PullRequestRecord(state=PullRequestState.CLOSED, merged_at=MERGE_TIME)
    return WorkRecords(
        scratch_repository.project_root,
        RecordedPullRequestSource(
            records={
                item_pull_request("open-pull-request"): PullRequestRecord(
                    state=PullRequestState.OPEN
                ),
                item_pull_request("merged-pull-request"): merged,
                item_pull_request("done"): merged,
                UntrackedPullRequest.OPEN.pull_request: PullRequestRecord(
                    state=PullRequestState.OPEN
                ),
                UntrackedPullRequest.MERGED.pull_request: merged,
                UntrackedPullRequest.CLOSED.pull_request: PullRequestRecord(
                    state=PullRequestState.CLOSED
                ),
            },
            read_failures={
                UNREADABLE_REPOSITORY: refusal(
                    UNREADABLE_REPOSITORY, HTTPStatus.NOT_FOUND
                )
            },
        ),
        issue_client(),
    )


# %% the routing table


@pytest.mark.parametrize(
    ("target", "situation", "skill"),
    [
        pytest.param(
            PlanItemTarget(ROUTED_MANIFEST.identifier, "untouched"),
            WorkSituation.ITEM_NOT_STARTED,
            PlanItemKickoffSkill,
            id="item without branch or pull request, not started: kickoff",
        ),
        pytest.param(
            PlanItemTarget(ROUTED_MANIFEST.identifier, "branched"),
            WorkSituation.ITEM_UNDERWAY,
            PlanItemResolveSkill,
            id="item with a branch: resolve",
        ),
        pytest.param(
            PlanItemTarget(ROUTED_MANIFEST.identifier, "held-before-start"),
            WorkSituation.ITEM_UNDERWAY,
            PlanItemResolveSkill,
            id="item blocked before it had a branch: resolve",
        ),
        pytest.param(
            PlanItemTarget(ROUTED_MANIFEST.identifier, "open-pull-request"),
            WorkSituation.ITEM_UNDERWAY,
            PlanItemResolveSkill,
            id="item with an open pull request: resolve",
        ),
        pytest.param(
            PlanItemTarget(ROUTED_MANIFEST.identifier, "merged-pull-request"),
            WorkSituation.ITEM_LANDED,
            None,
            id="item whose pull request merged: nothing",
        ),
        pytest.param(
            PlanItemTarget(ROUTED_MANIFEST.identifier, "done"),
            WorkSituation.ITEM_LANDED,
            None,
            id="item recorded done: nothing",
        ),
        pytest.param(
            PlanItemTarget(ROUTED_MANIFEST.identifier, "unreadable-pull-request"),
            WorkSituation.NOT_CHECKED,
            None,
            id="item whose pull request cannot be read: not checked",
        ),
        pytest.param(
            NumberedTarget(
                IssueReference(
                    PLAN_REPOSITORY, item_pull_request("open-pull-request").number
                )
            ),
            WorkSituation.ITEM_UNDERWAY,
            PlanItemResolveSkill,
            id="pull request an item records: that item's route",
        ),
        pytest.param(
            NumberedTarget(UntrackedPullRequest.OPEN),
            WorkSituation.PULL_REQUEST_OPEN,
            PullRequestResolveSkill,
            id="open pull request no item records: resolve",
        ),
        pytest.param(
            NumberedTarget(UntrackedPullRequest.MERGED),
            WorkSituation.PULL_REQUEST_CLOSED,
            None,
            id="merged pull request no item records: nothing",
        ),
        pytest.param(
            NumberedTarget(UntrackedPullRequest.CLOSED),
            WorkSituation.PULL_REQUEST_CLOSED,
            None,
            id="closed pull request no item records: nothing",
        ),
        pytest.param(
            NumberedTarget(MISSING_NUMBER),
            WorkSituation.NO_SUCH_NUMBER,
            None,
            id="number with neither issue nor pull request: nothing",
        ),
        pytest.param(
            NumberedTarget(
                IssueReference(
                    ROUTED_MANIFEST.repository_of(BRIEFED_ITEM),
                    BRIEFED_ITEM.issue_number,
                )
            ),
            WorkSituation.ITEM_NOT_STARTED,
            PlanItemKickoffSkill,
            id="issue an item records: that item's route",
        ),
        pytest.param(
            NumberedTarget(UntrackedIssue.NOT_STARTED),
            WorkSituation.ISSUE_NOT_STARTED,
            IssueKickoffSkill,
            id="open issue no open pull request mentions: kickoff",
        ),
        pytest.param(
            NumberedTarget(UntrackedIssue.UNDERWAY),
            WorkSituation.ISSUE_UNDERWAY,
            IssueResolveSkill,
            id="open issue an open pull request mentions: resolve",
        ),
        pytest.param(
            NumberedTarget(UntrackedIssue.CLOSED),
            WorkSituation.ISSUE_CLOSED,
            None,
            id="closed issue: nothing",
        ),
        pytest.param(
            NumberedTarget(UntrackedPullRequest.UNREADABLE),
            WorkSituation.NOT_CHECKED,
            None,
            id="pull request on a repository that cannot be read: not checked",
        ),
        pytest.param(
            DescriptionTarget("add a dark theme"),
            WorkSituation.NEW_WORK,
            PullRequestKickoffSkill,
            id="description: kickoff",
        ),
        pytest.param(
            IssueListingTarget(RecentIssues(5, "reporter")),
            WorkSituation.ISSUE_LISTING,
            IssuePromptsSkill,
            id="listing of issues: prompts",
        ),
    ],
)
def test_a_target_is_routed_by_its_recorded_state(
    records: WorkRecords,
    target: WorkTarget,
    situation: WorkSituation,
    skill: type[Skill] | None,
):
    route = target.route(records, RunOptions())

    assert route.situation is situation
    assert (route.invocation.skill if route.invocation else None) is skill


@pytest.mark.parametrize(
    "target",
    [
        PlanItemTarget(ROUTED_MANIFEST.identifier, "unreadable-pull-request"),
        NumberedTarget(UntrackedPullRequest.UNREADABLE),
    ],
)
def test_a_route_not_checked_names_the_repository_that_was_refused(
    records: WorkRecords, target: WorkTarget
):
    route = target.route(records, RunOptions())

    assert route.unreadable_repository == UNREADABLE_REPOSITORY


def test_an_item_recorded_done_lands_without_reading_its_pull_request(
    records: WorkRecords,
):
    PlanItemTarget(ROUTED_MANIFEST.identifier, "done").route(records, RunOptions())

    assert item_pull_request("done") not in records.pull_request_source.looked_up


def test_a_routed_item_is_passed_by_plan_and_id(records: WorkRecords):
    route = PlanItemTarget(ROUTED_MANIFEST.identifier, "untouched").route(
        records, RunOptions()
    )

    assert route.invocation.arguments == (ROUTED_MANIFEST.identifier, "untouched")


def test_a_routed_pull_request_is_passed_by_number(records: WorkRecords):
    route = NumberedTarget(UntrackedPullRequest.OPEN).route(records, RunOptions())

    assert route.invocation.arguments == (str(UntrackedPullRequest.OPEN.number),)


def test_a_routed_issue_is_passed_by_its_page(records: WorkRecords):
    route = NumberedTarget(UntrackedIssue.NOT_STARTED).route(records, RunOptions())

    assert route.invocation.arguments == (UntrackedIssue.NOT_STARTED.url,)


def test_a_closed_issue_is_routed_without_reading_its_timeline(records: WorkRecords):
    NumberedTarget(UntrackedIssue.CLOSED).route(records, RunOptions())

    assert timeline_path(UntrackedIssue.CLOSED) not in records.client.reads


@pytest.mark.parametrize(
    ("recent", "arguments"),
    [
        (
            RecentIssues(5, "reporter"),
            (IssuePromptsOption.AUTHOR, "reporter", IssuePromptsOption.RECENT, "5"),
        ),
        (RecentIssues(5), (IssuePromptsOption.RECENT, "5")),
    ],
)
def test_a_routed_listing_is_passed_by_its_filters(
    records: WorkRecords, recent: RecentIssues, arguments: tuple[str, ...]
):
    route = IssueListingTarget(recent).route(records, RunOptions())

    assert route.invocation.arguments == arguments


def test_a_listing_asked_for_in_worktrees_asks_it_of_each_prompt_not_of_itself(
    records: WorkRecords,
):
    route = IssueListingTarget(RecentIssues(5), True).route(
        records, RunOptions()
    )

    assert route.invocation.arguments[-1] == WorkRoutingOption.WORKTREE
    assert route.invocation.options.in_worktree is False


def test_the_named_mode_is_passed_after_the_target(records: WorkRecords):
    route = DescriptionTarget("add a dark theme").route(
        records, RunOptions(mode=ExecutionMode.PLAN)
    )

    assert route.invocation.arguments == ("add a dark theme", ExecutionMode.PLAN.value)


# %% what the command line names


@pytest.mark.parametrize(
    ("words", "target"),
    [
        pytest.param(
            ("issue-work", "kickoff-split"),
            PlanItemTarget("issue-work", "kickoff-split"),
            id="two words: a plan item",
        ),
        pytest.param(
            ("#12",),
            NumberedTarget(IssueReference(PLAN_REPOSITORY, 12)),
            id="#12: a number of the checkout's repository",
        ),
        pytest.param(
            ("12",),
            NumberedTarget(IssueReference(PLAN_REPOSITORY, 12)),
            id="12: a number of the checkout's repository",
        ),
        pytest.param(
            ("https://github.com/someone/else/pull/5",),
            NumberedTarget(IssueReference(Repository("someone", "else"), 5)),
            id="a pull request's URL: that pull request",
        ),
        pytest.param(
            ("add a dark theme",),
            DescriptionTarget("add a dark theme"),
            id="one word that is no number: a description",
        ),
        pytest.param(
            ("add", "a", "dark", "theme"),
            DescriptionTarget("add a dark theme"),
            id="more than two words: a description",
        ),
    ],
)
def test_the_words_name_a_target(words: tuple[str, ...], target: WorkTarget):
    assert WorkTarget.from_words(words, PLAN_REPOSITORY) == target


@pytest.mark.parametrize(
    ("words", "work_request"),
    [
        pytest.param(
            ("issue-work", "kickoff-split", ExecutionMode.AUTO.value),
            WorkRequest(
                PlanItemTarget("issue-work", "kickoff-split"),
                RunOptions(ExecutionMode.AUTO),
            ),
            id="a mode after a target: the mode",
        ),
        pytest.param(
            ("#12", ExecutionMode.PLAN.value),
            WorkRequest(
                NumberedTarget(IssueReference(PLAN_REPOSITORY, 12)),
                RunOptions(ExecutionMode.PLAN),
            ),
            id="a mode after a number: the mode",
        ),
        pytest.param(
            (ExecutionMode.PLAN.value,),
            WorkRequest(DescriptionTarget(ExecutionMode.PLAN.value), RunOptions()),
            id="a mode alone: a description",
        ),
    ],
)
def test_a_last_word_naming_a_mode_is_the_mode(
    words: tuple[str, ...], work_request: WorkRequest
):
    assert WorkRequest.from_words(words, False, PLAN_REPOSITORY) == work_request


def test_a_target_beside_a_listing_of_issues_is_refused():
    with pytest.raises(TargetBesideIssueListingError):
        route("12", lists_issues=True)


def test_a_worktree_request_reaches_the_run(records: WorkRecords):
    request = WorkRequest.from_words(("add a dark theme",), True, PLAN_REPOSITORY)

    route = request.target.route(records, request.options)

    assert route.invocation.options.in_worktree is True


# %% exit statuses


@pytest.mark.parametrize(
    ("situation", "exit_code"),
    [
        (WorkSituation.ITEM_NOT_STARTED, WorkRoutingExitCode.SUCCESS),
        (WorkSituation.ITEM_UNDERWAY, WorkRoutingExitCode.SUCCESS),
        (WorkSituation.PULL_REQUEST_OPEN, WorkRoutingExitCode.SUCCESS),
        (WorkSituation.NEW_WORK, WorkRoutingExitCode.SUCCESS),
        (WorkSituation.ITEM_LANDED, WorkRoutingExitCode.NOTHING_TO_RUN),
        (WorkSituation.PULL_REQUEST_CLOSED, WorkRoutingExitCode.NOTHING_TO_RUN),
        (WorkSituation.ISSUE_NOT_STARTED, WorkRoutingExitCode.SUCCESS),
        (WorkSituation.ISSUE_UNDERWAY, WorkRoutingExitCode.SUCCESS),
        (WorkSituation.ISSUE_LISTING, WorkRoutingExitCode.SUCCESS),
        (WorkSituation.ISSUE_CLOSED, WorkRoutingExitCode.NOTHING_TO_RUN),
        (WorkSituation.NO_SUCH_NUMBER, WorkRoutingExitCode.NOTHING_TO_RUN),
        (WorkSituation.NOT_CHECKED, WorkRoutingExitCode.NOT_CHECKED),
    ],
)
def test_each_situation_exits_with_what_it_leaves_to_do(
    situation: WorkSituation, exit_code: WorkRoutingExitCode
):
    assert situation.exit_code is exit_code
