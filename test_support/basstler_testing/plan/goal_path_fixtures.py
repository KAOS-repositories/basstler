"""
The plans, goals and pull requests test_goal_path.py and the plan site's goal page tests share.
"""

from __future__ import annotations
from enum import StrEnum
import pytest
from basstler.github.pull_request_state import PullRequestRecord, PullRequestState
from basstler.github.states import CombinedCheckState
from basstler.github.repository import PullRequestReference, Repository
from basstler.locations import ProjectLocation
from basstler.plan.dependencies import DependencyReference, PlanDirectory
from basstler.plan.goal import Goal
from basstler.plan.goal_path import (
    GoalPath,
    MilestoneProgress,
    PathStep,
)
from basstler.plan.structure import Item, Plan
from basstler.text_file import TextFile
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.recorded_pull_requests import RecordedPullRequestSource


class GoalPlanId(StrEnum):
    """
    The plans the goal's path runs through.
    """

    REVIEW_TRIAGE = "review-triage"
    """
    The plan holding the goal's targets.
    """

    PACKAGES = "basstler-packages"
    """
    The plan one target depends into.
    """


class StepId(StrEnum):
    """
    The items the tests single out, each for the state its plan records it in.
    """

    NOT_STARTED_BEHIND_DRAFTS = "rule-fix-triage"
    """
    Not started, depending on two items whose pull requests are drafts.
    """

    IN_PROGRESS = "move-triage"
    """
    In progress, depending on nothing.
    """

    BEHIND_ANOTHER_PLAN = "action-plan-triage"
    """
    A target depending on :attr:`IN_ANOTHER_PLAN`.
    """

    IN_ANOTHER_PLAN = "uv-workspace"
    """
    In :attr:`GoalPlanId.PACKAGES`.
    """

    STACKED_WITH_PULL_REQUEST = "actions-marking"
    """
    In progress with a pull request, depending on an item that has one too.
    """

    IN_PROGRESS_WITH_BLOCKER = "viewed-marking-workflow"
    """
    In progress with a pull request, its plan recording a blocker.
    """

    OUTSIDE_THE_PATH = "pypi-release"
    """
    In :attr:`GoalPlanId.PACKAGES`, which no target depends on.
    """


GOAL = Goal.from_yaml(
    (
        DatasetLocation.GOAL_PLANS
        / ProjectLocation.PLAN_GOALS.name
        / "mechanical-files-viewed.yaml"
    ).read_text(encoding="utf-8")
)


"""
The goal every path is computed for.
"""


MILESTONE_GOAL = Goal.from_yaml(TextFile(DatasetLocation.MILESTONE_GOAL).read())
"""
The goal over the same plans that groups its items into milestones.
"""


class MilestoneId(StrEnum):
    """
    The milestones of :data:`MILESTONE_GOAL`, each for what the tests single it out for.
    """

    MOVES_TRIAGED = "moves-triaged"
    """
    Bundles an item in progress that depends on nothing.
    """

    RULE_FIXES_LANDED = "rule-fixes-landed"
    """
    Bundles an item in progress that depends on nothing.
    """

    REVIEW_DIFF_REDUCED = "review-diff-reduced"
    """
    Bundles a not-started item that reaches both milestones above through an item no
    milestone bundles.
    """

    ACTIONS_MARK_VIEWED = "actions-mark-viewed"
    """
    Bundles two items, one of which depends on an item whose plan records a blocker.
    """


def reference_of(
    item_identifier: str, plan_id: str = GoalPlanId.REVIEW_TRIAGE
) -> DependencyReference:
    """
    :param item_identifier: An item's id.
    :param plan_id: The plan holding it.
    :return: The reference a path names that item by.
    """
    return DependencyReference(item_identifier=item_identifier, plan_id=plan_id)


@pytest.fixture
def plan_directory() -> PlanDirectory:
    """
    :return: The plans the goal spans, read afresh.
    """
    return PlanDirectory(DatasetLocation.GOAL_PLANS)


def pull_request_reference_of(plan: Plan, item: Item) -> PullRequestReference:
    """
    :param plan: The plan holding the item.
    :param item: An item with a pull request.
    :return: That pull request.
    """
    return PullRequestReference(
        Repository.parse(item.repository or plan.default_repository),
        item.pull_request_number,
    )


def recorded_pull_requests(
    draft: bool,
    merged_items: frozenset[str] = frozenset(),
    failing_items: frozenset[str] = frozenset(),
) -> RecordedPullRequestSource:
    """
    :param draft: Whether every open pull request is a draft.
    :param merged_items: The ids of the items whose pull requests have merged.
    :param failing_items: The ids of the items whose pull requests' checks failed.
    :return: A pull request for every item of the spanned plans that names one.
    """
    directory = PlanDirectory(DatasetLocation.GOAL_PLANS)
    records = {}
    for plan in map(directory.plan, GoalPlanId):
        for item in plan.items:
            if item.pull_request_number is None:
                continue
            merged = item.identifier in merged_items
            records[pull_request_reference_of(plan, item)] = PullRequestRecord(
                state=PullRequestState.CLOSED if merged else PullRequestState.OPEN,
                draft=draft and not merged,
                merged_at="2026-11-15T00:00:00+00:00" if merged else None,
                check_state=CombinedCheckState.FAILURE
                if item.identifier in failing_items
                else CombinedCheckState.SUCCESS,
            )
    return RecordedPullRequestSource(records=records)


def path_with(
    plan_directory: PlanDirectory, pull_requests: RecordedPullRequestSource
) -> GoalPath:
    """
    :return: The goal's path over the plans, with those pull requests.
    """
    return GoalPath.compute(GOAL, plan_directory, pull_requests)


def milestone_goal_waiting(waits: dict[str, list[str]]) -> Goal:
    """
    :param waits: The milestones each milestone is to wait for on the goal's say, by id.
    :return: :data:`MILESTONE_GOAL` with those waits added.
    """
    written = MILESTONE_GOAL.to_json()
    for milestone in written["milestones"]:
        milestone["after"] = waits.get(milestone["id"], [])
    return Goal.from_json(written)


class LaneId(StrEnum):
    """
    The lanes :func:`milestone_goal_in_lanes` shares the milestones into.
    """

    TRIAGE = "triage"
    """
    Holds the moves and the reduced review diff, carried by :data:`LANE_OWNER`.
    """

    FIXES = "fixes"
    """
    Holds the rule fixes, carried by nobody yet.
    """


LANE_OWNER = "triage-carrier"
"""
The GitHub login carrying :attr:`LaneId.TRIAGE`.
"""


def milestone_goal_in_lanes() -> Goal:
    """
    :return: :data:`MILESTONE_GOAL` with its milestones shared into the lanes of
        :class:`LaneId`; the action marking is left in none.
    """
    written = MILESTONE_GOAL.to_json()
    written["lanes"] = [
        {"id": LaneId.TRIAGE, "title": "Triage", "owner": LANE_OWNER},
        {"id": LaneId.FIXES, "title": "Rule fixes"},
    ]
    lane_of = {
        MilestoneId.MOVES_TRIAGED: LaneId.TRIAGE,
        MilestoneId.REVIEW_DIFF_REDUCED: LaneId.TRIAGE,
        MilestoneId.RULE_FIXES_LANDED: LaneId.FIXES,
    }
    for milestone in written["milestones"]:
        milestone["lane"] = lane_of.get(milestone["id"])
    return Goal.from_json(written)


GOAL_DESCRIPTION = "Mechanical files stop costing reviewers time."
"""
The description :func:`described_milestone_goal` carries.
"""

GOAL_LINK = {"title": "Research summary", "url": "https://example.org/research"}
"""
The one link :func:`described_milestone_goal` carries, as a goal file writes it.
"""

MILESTONE_NOTE = "Start from the move proofs already on the stack."
"""
The note on the first milestone of :func:`described_milestone_goal`.
"""


def described_milestone_goal() -> Goal:
    """
    :return: :data:`MILESTONE_GOAL` with :data:`GOAL_DESCRIPTION`, :data:`GOAL_LINK`
        and :data:`MILESTONE_NOTE`.
    """
    written = MILESTONE_GOAL.to_json()
    written["description"] = GOAL_DESCRIPTION
    written["links"] = [GOAL_LINK]
    written["milestones"][0]["note"] = MILESTONE_NOTE
    return Goal.from_json(written)


def goal_with_milestones(milestones: dict[str, list[str]]) -> Goal:
    """
    :param milestones: The items of each milestone, by milestone id.
    :return: A goal over the goal plans grouped into those milestones.
    """
    return Goal.from_json(
        {
            "id": "regrouped",
            "title": "The goal's items, grouped another way",
            "milestones": [
                {"id": identifier, "title": identifier, "items": items}
                for identifier, items in milestones.items()
            ],
        }
    )


CIRCULAR_MILESTONES = {
    "moves-and-action-plans": [
        reference_of(StepId.IN_PROGRESS).text,
        reference_of(StepId.BEHIND_ANOTHER_PLAN).text,
    ],
    "rule-fix-triage": [reference_of(StepId.NOT_STARTED_BEHIND_DRAFTS).text],
}
"""
Two milestones that wait for each other through the plans: action-plan triage in the
first depends on rule-fix triage, the second, which depends on the moves in the first.
"""


def milestone_path_with(pull_requests: RecordedPullRequestSource) -> GoalPath:
    """
    :return: :data:`MILESTONE_GOAL`'s path over the goal plans, with those pull requests.
    """
    return GoalPath.compute(
        MILESTONE_GOAL, PlanDirectory(DatasetLocation.GOAL_PLANS), pull_requests
    )


def milestone_of(path: GoalPath, identifier: str) -> MilestoneProgress:
    """
    :return: The path's progress of the milestone with that id.
    """
    (progress,) = [
        progress
        for progress in path.milestones
        if progress.milestone.identifier == identifier
    ]
    return progress


def step_of(path: GoalPath, reference: DependencyReference) -> PathStep:
    """
    :return: The path's step for the referenced item.
    """
    (step,) = [step for step in path.steps if step.reference == reference]
    return step
