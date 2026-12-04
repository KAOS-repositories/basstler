"""
Tests for the waits a goal declares between its milestones beyond its plans' dependencies.
"""

from __future__ import annotations

import pydantic
import pytest

from basstler.plan.dependencies import PlanDirectory
from basstler.plan.exceptions import MilestoneCycleError
from basstler.plan.goal import Goal
from basstler.plan.goal_path import GoalPath, MilestoneState
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.plan.goal_path_fixtures import (
    MilestoneId,
    milestone_goal_waiting as goal_waiting,
    milestone_of,
    recorded_pull_requests,
)

# %% a goal with waits of its own


def path_of(goal: Goal, draft: bool) -> GoalPath:
    """
    :param goal: A goal over the goal plans.
    :param draft: Whether every open pull request is a draft.
    :return: The goal's path.
    """
    return GoalPath.compute(
        goal, PlanDirectory(DatasetLocation.GOAL_PLANS), recorded_pull_requests(draft)
    )


# %% layering


class TestWavesWithTheGoalsWaits:
    """
    A milestone is layered after the milestones the goal makes it wait for, as after
    those its items depend on.
    """

    def test_a_goal_wait_moves_a_milestone_to_a_later_wave(self):
        """
        Waiting for a first-wave milestone puts the moves in the second wave, and the
        milestone after them in the third.
        """
        path = path_of(
            goal_waiting({MilestoneId.MOVES_TRIAGED: [MilestoneId.RULE_FIXES_LANDED]}),
            draft=True,
        )

        assert (
            milestone_of(path, MilestoneId.MOVES_TRIAGED).wave,
            milestone_of(path, MilestoneId.REVIEW_DIFF_REDUCED).wave,
        ) == (2, 3)

    def test_a_goal_wait_is_reported_apart_from_the_plans_waits(self):
        """
        The goal's wait is listed as the goal's, not as the plans'.
        """
        path = path_of(
            goal_waiting({MilestoneId.MOVES_TRIAGED: [MilestoneId.RULE_FIXES_LANDED]}),
            draft=True,
        )
        moves = milestone_of(path, MilestoneId.MOVES_TRIAGED)

        assert (moves.awaited, moves.awaited_on_goal) == (
            (),
            (MilestoneId.RULE_FIXES_LANDED,),
        )

    def test_a_goal_wait_the_plans_already_make_is_not_repeated(self):
        """
        A wait the items' dependencies already give stays the plans' alone.
        """
        path = path_of(
            goal_waiting(
                {MilestoneId.REVIEW_DIFF_REDUCED: [MilestoneId.MOVES_TRIAGED]}
            ),
            draft=True,
        )

        assert milestone_of(path, MilestoneId.REVIEW_DIFF_REDUCED).awaited_on_goal == ()

    def test_goal_waits_in_a_circle_are_refused(self):
        """
        Two milestones waiting for each other leave no order to compute.
        """
        path = path_of(
            goal_waiting(
                {
                    MilestoneId.MOVES_TRIAGED: [MilestoneId.RULE_FIXES_LANDED],
                    MilestoneId.RULE_FIXES_LANDED: [MilestoneId.MOVES_TRIAGED],
                }
            ),
            draft=True,
        )

        with pytest.raises(MilestoneCycleError):
            path.milestones


# %% readiness


class TestReadinessWithTheGoalsWaits:
    """
    A milestone is not ready while a milestone the goal makes it wait for is not done.
    """

    def test_an_unfinished_goal_wait_keeps_it_waiting(self):
        """
        Rule-fix triage could start, but its milestone waits for the action marking.
        """
        path = path_of(
            goal_waiting(
                {MilestoneId.REVIEW_DIFF_REDUCED: [MilestoneId.ACTIONS_MARK_VIEWED]}
            ),
            draft=False,
        )

        assert (
            milestone_of(path, MilestoneId.REVIEW_DIFF_REDUCED).state
            is MilestoneState.WAITING
        )

    def test_without_the_goal_wait_it_is_ready(self):
        """
        The same milestone with no wait of the goal's is ready.
        """
        path = path_of(goal_waiting({}), draft=False)

        assert (
            milestone_of(path, MilestoneId.REVIEW_DIFF_REDUCED).state
            is MilestoneState.READY
        )


# %% the goal file


class TestTheGoalsWaitsInItsFile:
    """
    A goal file's waits name milestones of the same goal.
    """

    def test_a_wait_for_an_unknown_milestone_is_refused(self):
        """
        A wait names a milestone the goal has.
        """
        with pytest.raises(pydantic.ValidationError):
            goal_waiting({MilestoneId.MOVES_TRIAGED: ["no-such-milestone"]})

    def test_a_milestone_waiting_for_itself_is_refused(self):
        """
        A milestone never waits for itself.
        """
        with pytest.raises(pydantic.ValidationError):
            goal_waiting({MilestoneId.MOVES_TRIAGED: [MilestoneId.MOVES_TRIAGED]})

    def test_the_waits_are_written_back(self):
        """
        A goal's waits survive being written and read again.
        """
        goal = goal_waiting(
            {MilestoneId.MOVES_TRIAGED: [MilestoneId.RULE_FIXES_LANDED]}
        )

        assert Goal.from_yaml(goal.render()) == goal
