"""
Tests for a goal's lanes: the lines of work its milestones are shared out into.
"""

from __future__ import annotations

import pydantic
import pytest

from basstler.plan.dependencies import PlanDirectory
from basstler.plan.goal import Goal
from basstler.plan.goal_path import GoalPath, LaneProgress
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.plan.goal_path_fixtures import (
    LANE_OWNER,
    LaneId,
    MilestoneId,
    StepId,
    milestone_goal_in_lanes,
    recorded_pull_requests,
)

# %% the lanes of a path


def lane_of(
    draft: bool, identifier: str, merged_items: frozenset[str] = frozenset()
) -> LaneProgress:
    """
    :param draft: Whether every open pull request is a draft.
    :param identifier: A lane's id.
    :param merged_items: The ids of the items whose pull requests have merged.
    :return: That lane's progress on the lane goal's path.
    """
    path = GoalPath.compute(
        milestone_goal_in_lanes(),
        PlanDirectory(DatasetLocation.GOAL_PLANS),
        recorded_pull_requests(draft, merged_items=merged_items),
    )
    (lane,) = [lane for lane in path.lanes if lane.lane.identifier == identifier]
    return lane


class TestWhatALaneHolds:
    """
    A lane holds the milestones that name it, in goal order.
    """

    def test_it_holds_its_milestones_in_goal_order(self):
        """
        The triage lane holds the moves, then the reduced review diff.
        """
        lane = lane_of(draft=True, identifier=LaneId.TRIAGE)

        assert [progress.milestone.identifier for progress in lane.milestones] == [
            MilestoneId.MOVES_TRIAGED,
            MilestoneId.REVIEW_DIFF_REDUCED,
        ]

    def test_its_report_names_who_carries_it(self):
        """
        The lane's report carries its owner's login.
        """
        assert (
            lane_of(draft=True, identifier=LaneId.TRIAGE).report().lane.owner
            == LANE_OWNER
        )


class TestHowFarALaneIs:
    """
    A lane reports which of its milestones are done and which can start now.
    """

    def test_it_counts_a_done_milestone(self):
        """
        With the moves merged, the triage lane has the moves done.
        """
        lane = lane_of(
            draft=False,
            identifier=LaneId.TRIAGE,
            merged_items=frozenset({StepId.IN_PROGRESS}),
        )

        assert lane.report().done_milestones == [MilestoneId.MOVES_TRIAGED]

    def test_it_counts_a_ready_milestone(self):
        """
        With drafts out of review, the reduced review diff can start.
        """
        lane = lane_of(draft=False, identifier=LaneId.TRIAGE)

        assert lane.report().ready_milestones == [MilestoneId.REVIEW_DIFF_REDUCED]

    def test_the_printed_path_has_a_line_per_lane(self):
        """
        Each lane has its line in the printed path.
        """
        path = GoalPath.compute(
            milestone_goal_in_lanes(),
            PlanDirectory(DatasetLocation.GOAL_PLANS),
            recorded_pull_requests(draft=True),
        )
        printed = path.render().splitlines()

        assert [path.lane_line(lane) in printed for lane in path.report().lanes] == [
            True,
            True,
        ]


class TestTheLanesInTheGoalFile:
    """
    A goal's lanes are unique, and its milestones name only them.
    """

    def test_a_milestone_naming_an_unknown_lane_is_refused(self):
        """
        A milestone's lane is one the goal lists.
        """
        written = milestone_goal_in_lanes().to_json()
        written["milestones"][0]["lane"] = "no-such-lane"

        with pytest.raises(pydantic.ValidationError):
            Goal.from_json(written)

    def test_two_lanes_with_one_id_are_refused(self):
        """
        Lane ids are unique within their goal.
        """
        written = milestone_goal_in_lanes().to_json()
        written["lanes"].append(written["lanes"][0])

        with pytest.raises(pydantic.ValidationError):
            Goal.from_json(written)

    def test_the_lanes_are_written_back(self):
        """
        A goal's lanes survive being written and read again.
        """
        goal = milestone_goal_in_lanes()

        assert Goal.from_yaml(goal.render()) == goal
