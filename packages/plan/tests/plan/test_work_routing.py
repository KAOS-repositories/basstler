"""
Tests for basstler.plan.work_routing: which skill works on a target, decided from the
notes branch and GitHub alone.
"""

from __future__ import annotations

from datetime import UTC, datetime
from http import HTTPStatus

import pytest

from basstler.github.pull_request_state import PullRequestRecord, PullRequestState
from basstler.github.repository import PullRequestReference, Repository
from basstler.locations import PluginLocation
from basstler.plan.contribution import (
    PlanItemKickoffSkill,
    PlanItemResolveSkill,
    PullRequestKickoffSkill,
    PullRequestResolveSkill,
)
from basstler.plan.item_mode import ExecutionMode
from basstler.plan.model import ManifestKey, PlanDocument, PlanManifest
from basstler.plan.work_routing import (
    DescriptionTarget,
    PlanItemTarget,
    PullRequestTarget,
    RunOptions,
    WorkRecords,
    WorkRequest,
    WorkRoutingExitCode,
    WorkSituation,
    WorkTarget,
)
from basstler.playbook.skill import Skill
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.pull_request_api import refusal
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

    OPEN = PullRequestReference(PLAN_REPOSITORY, 31)
    """
    Still open.
    """

    MERGED = PullRequestReference(PLAN_REPOSITORY, 32)
    """
    Merged.
    """

    CLOSED = PullRequestReference(PLAN_REPOSITORY, 33)
    """
    Closed without merging.
    """

    MISSING = PullRequestReference(PLAN_REPOSITORY, 34)
    """
    A number the repository has no pull request of.
    """

    UNREADABLE = PullRequestReference(UNREADABLE_REPOSITORY, 35)
    """
    On the repository the token is refused.
    """


MERGE_TIME = datetime(2026, 1, 1, tzinfo=UTC)
"""
When every merged pull request merged.
"""


@pytest.fixture
def records(scratch_repository: ScratchRepository) -> WorkRecords:
    """
    :return: A notes branch carrying the routed plan, and the live state of its pull
        requests and of the untracked ones.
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
                UntrackedPullRequest.OPEN: PullRequestRecord(
                    state=PullRequestState.OPEN
                ),
                UntrackedPullRequest.MERGED: merged,
                UntrackedPullRequest.CLOSED: PullRequestRecord(
                    state=PullRequestState.CLOSED
                ),
            },
            read_failures={
                UNREADABLE_REPOSITORY: refusal(
                    UNREADABLE_REPOSITORY, HTTPStatus.NOT_FOUND
                )
            },
        ),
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
            PullRequestTarget(item_pull_request("open-pull-request")),
            WorkSituation.ITEM_UNDERWAY,
            PlanItemResolveSkill,
            id="pull request an item records: that item's route",
        ),
        pytest.param(
            PullRequestTarget(UntrackedPullRequest.OPEN),
            WorkSituation.PULL_REQUEST_OPEN,
            PullRequestResolveSkill,
            id="open pull request no item records: resolve",
        ),
        pytest.param(
            PullRequestTarget(UntrackedPullRequest.MERGED),
            WorkSituation.PULL_REQUEST_CLOSED,
            None,
            id="merged pull request no item records: nothing",
        ),
        pytest.param(
            PullRequestTarget(UntrackedPullRequest.CLOSED),
            WorkSituation.PULL_REQUEST_CLOSED,
            None,
            id="closed pull request no item records: nothing",
        ),
        pytest.param(
            PullRequestTarget(UntrackedPullRequest.MISSING),
            WorkSituation.NO_SUCH_PULL_REQUEST,
            None,
            id="number with no pull request: nothing",
        ),
        pytest.param(
            PullRequestTarget(UntrackedPullRequest.UNREADABLE),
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
        PullRequestTarget(UntrackedPullRequest.UNREADABLE),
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
    route = PullRequestTarget(UntrackedPullRequest.OPEN).route(records, RunOptions())

    assert route.invocation.arguments == (str(UntrackedPullRequest.OPEN.number),)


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
            PullRequestTarget(PullRequestReference(PLAN_REPOSITORY, 12)),
            id="#12: a pull request of the checkout's repository",
        ),
        pytest.param(
            ("12",),
            PullRequestTarget(PullRequestReference(PLAN_REPOSITORY, 12)),
            id="12: a pull request of the checkout's repository",
        ),
        pytest.param(
            ("https://github.com/someone/else/pull/5",),
            PullRequestTarget(PullRequestReference(Repository("someone", "else"), 5)),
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
                PullRequestTarget(PullRequestReference(PLAN_REPOSITORY, 12)),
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
        (WorkSituation.NO_SUCH_PULL_REQUEST, WorkRoutingExitCode.NOTHING_TO_RUN),
        (WorkSituation.NOT_CHECKED, WorkRoutingExitCode.NOT_CHECKED),
    ],
)
def test_each_situation_exits_with_what_it_leaves_to_do(
    situation: WorkSituation, exit_code: WorkRoutingExitCode
):
    assert situation.exit_code is exit_code
