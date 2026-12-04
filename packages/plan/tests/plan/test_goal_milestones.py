"""
Tests for a goal's milestones: what each bundles, what it waits for and how far it is.
"""

from __future__ import annotations

import pydantic
import pytest

from basstler.plan.dependencies import PlanDirectory
from basstler.plan.exceptions import MilestoneCycleError
from basstler.plan.goal import Goal
from basstler.plan.goal_path import GoalPath, MilestoneMap, MilestoneState
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.plan.goal_path_fixtures import (
    CIRCULAR_MILESTONES,
    MILESTONE_GOAL,
    MilestoneId,
    StepId,
    goal_with_milestones,
    milestone_of,
    milestone_path_with,
    recorded_pull_requests,
    reference_of,
)
from basstler_testing.plan.owner_steps_fixtures import StepId as OwnerStepId
from basstler_testing.plan.owner_steps_fixtures import path_with as owner_path_with
from basstler_testing.plan.owner_steps_fixtures import (
    reference_of as owner_reference_of,
)

# %% what a milestone holds


class TestWhatAMilestoneBundles:
    """
    A milestone's steps are the items it names; an item no milestone names supports the
    first milestone that needs it.
    """

    def test_its_steps_are_the_items_it_names(self):
        """
        Each item a milestone lists is one of its steps, in the order it lists them.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))
        milestone = milestone_of(path, MilestoneId.ACTIONS_MARK_VIEWED)

        assert [step.reference for step in milestone.steps] == [
            reference_of(StepId.STACKED_WITH_PULL_REQUEST),
            reference_of(StepId.BEHIND_ANOTHER_PLAN),
        ]

    def test_an_unbundled_item_supports_the_first_milestone_needing_it(self):
        """
        The item between a milestone and the milestones it waits for is folded into the
        first milestone the goal lists that needs it, and into no later one.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))
        supporting = {
            progress.milestone.identifier: [
                step.reference for step in progress.supporting_steps
            ]
            for progress in path.milestones
        }

        assert (
            reference_of(StepId.NOT_STARTED_BEHIND_DRAFTS)
            in supporting[MilestoneId.REVIEW_DIFF_REDUCED]
        )
        assert (
            reference_of(StepId.NOT_STARTED_BEHIND_DRAFTS)
            not in supporting[MilestoneId.ACTIONS_MARK_VIEWED]
        )

    def test_the_goal_targets_every_bundled_item(self):
        """
        A milestone's items are on the path without being listed as targets.
        """
        assert (
            reference_of(StepId.BEHIND_ANOTHER_PLAN) in MILESTONE_GOAL.target_references
        )


# %% what a milestone waits for


class TestWhatAMilestoneWaitsFor:
    """
    A milestone waits for the milestones its items depend on, through items no
    milestone names, and its wave is how deep that waiting goes.
    """

    def test_it_waits_for_milestones_reached_through_unbundled_items(self):
        """
        The reduced review diff depends on rule-fix triage, which no milestone names and
        which depends on the moves and the rule fixes.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))

        assert set(milestone_of(path, MilestoneId.REVIEW_DIFF_REDUCED).awaited) == {
            MilestoneId.MOVES_TRIAGED,
            MilestoneId.RULE_FIXES_LANDED,
        }

    def test_a_milestone_waiting_for_none_is_in_the_first_wave(self):
        """
        Waves count from one.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))

        assert milestone_of(path, MilestoneId.MOVES_TRIAGED).wave == 1

    def test_a_milestone_is_one_wave_after_those_it_waits_for(self):
        """
        Waiting for first-wave milestones puts a milestone in the second wave.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))

        assert milestone_of(path, MilestoneId.REVIEW_DIFF_REDUCED).wave == 2


# %% how far a milestone is


class TestHowFarAMilestoneIs:
    """
    A milestone's state follows its items: done, blocked, in progress, ready or waiting.
    """

    def test_an_item_under_way_puts_it_in_progress(self):
        """
        A milestone whose item is in progress is in progress.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))

        assert (
            milestone_of(path, MilestoneId.MOVES_TRIAGED).state
            is MilestoneState.IN_PROGRESS
        )

    def test_it_is_done_once_its_items_merge(self):
        """
        A milestone whose every item has merged is done.
        """
        path = milestone_path_with(
            recorded_pull_requests(
                draft=False, merged_items=frozenset({StepId.IN_PROGRESS})
            )
        )

        assert (
            milestone_of(path, MilestoneId.MOVES_TRIAGED).state is MilestoneState.DONE
        )

    def test_a_blocker_on_a_supporting_item_blocks_it(self):
        """
        The item the action marking depends on records a blocker, so its milestone is
        blocked.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))

        assert (
            milestone_of(path, MilestoneId.ACTIONS_MARK_VIEWED).state
            is MilestoneState.BLOCKED
        )

    def test_it_waits_while_its_items_wait_for_drafts(self):
        """
        A not-started milestone whose every step waits is waiting.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))

        assert (
            milestone_of(path, MilestoneId.REVIEW_DIFF_REDUCED).state
            is MilestoneState.WAITING
        )

    def test_it_is_ready_once_a_step_can_start(self):
        """
        Dependencies out of draft let rule-fix triage start, which makes its milestone
        ready.
        """
        path = milestone_path_with(recorded_pull_requests(draft=False))

        assert (
            milestone_of(path, MilestoneId.REVIEW_DIFF_REDUCED).state
            is MilestoneState.READY
        )


# %% the report


class TestTheMilestonesReported:
    """
    The path's report and its printed form carry the milestones.
    """

    def test_the_report_lists_the_milestones_in_goal_order(self):
        """
        The report's milestones follow the goal's order.
        """
        report = milestone_path_with(recorded_pull_requests(draft=True)).report()

        assert [milestone.milestone.identifier for milestone in report.milestones] == [
            milestone.identifier for milestone in MILESTONE_GOAL.milestones
        ]

    def test_the_printed_path_shows_each_milestone(self):
        """
        Each milestone has its line in the printed path.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))
        printed = path.render().splitlines()

        assert [
            path.milestone_line(milestone) in printed
            for milestone in path.report().milestones
        ] == [True] * len(MILESTONE_GOAL.milestones)


# %% the goal file


class TestTheGoalFile:
    """
    A goal file with milestones is read, refused when inconsistent and written back.
    """

    def test_it_is_written_back_as_read(self):
        """
        Rendering the goal and reading it again gives the same goal.
        """
        assert Goal.from_yaml(MILESTONE_GOAL.render()) == MILESTONE_GOAL

    def test_a_goal_without_targets_or_milestones_is_refused(self):
        """
        A goal names at least one item.
        """
        with pytest.raises(pydantic.ValidationError):
            Goal.from_json({"id": "empty", "title": "Nothing"})

    def test_two_milestones_with_one_id_are_refused(self):
        """
        Milestone ids are unique within their goal.
        """
        milestone = MILESTONE_GOAL.milestones[0].to_json()

        with pytest.raises(pydantic.ValidationError):
            Goal.from_json(
                {"id": "twice", "title": "Twice", "milestones": [milestone, milestone]}
            )

    def test_an_item_in_two_milestones_is_refused(self):
        """
        An item is bundled by one milestone at most.
        """
        first = MILESTONE_GOAL.milestones[0].to_json()
        second = {**first, "id": "again"}

        with pytest.raises(pydantic.ValidationError):
            Goal.from_json(
                {"id": "shared", "title": "Shared", "milestones": [first, second]}
            )

    def test_a_goal_without_milestones_is_written_without_them(self):
        """
        Fields left empty stay out of the file.
        """
        goal = Goal(identifier="plain", title="Plain", targets=["plan/item"])

        assert "milestones" not in goal.render()


# %% the owner's turn


class TestAMilestoneOnTheOwnersTurn:
    """
    A milestone whose step the owner performs is ready once it is the owner's turn.
    """

    def test_the_owners_turn_makes_it_ready(self):
        """
        With the pull request before it out of draft, the owner can store the token, so
        the milestone bundling that step is ready.
        """
        goal = Goal.from_json(
            {
                "id": "token-stored",
                "title": "The token is stored",
                "milestones": [
                    {
                        "id": "token",
                        "title": "The owner stores the token",
                        "items": [owner_reference_of(OwnerStepId.OWNER).text],
                    }
                ],
            }
        )
        path = owner_path_with(
            PlanDirectory(DatasetLocation.OWNER_STEP_PLANS), draft=False, goal=goal
        )

        assert path.milestones[0].state is MilestoneState.READY


# %% milestones in a circle


class TestMilestonesInACircle:
    """
    Milestones whose items the plans make wait for each other have no order, and the
    goal says so instead of failing somewhere deeper.
    """

    def test_the_circle_is_named(self):
        """
        The map names the milestones that wait for each other.
        """
        path = GoalPath.compute(
            goal_with_milestones(CIRCULAR_MILESTONES),
            PlanDirectory(DatasetLocation.GOAL_PLANS),
            recorded_pull_requests(draft=True),
        )

        assert set(MilestoneMap.from_path(path).circle()) == set(CIRCULAR_MILESTONES)

    def test_the_path_refuses_milestones_in_a_circle(self):
        """
        Asking for the milestones' progress raises the error that names the circle.
        """
        path = GoalPath.compute(
            goal_with_milestones(CIRCULAR_MILESTONES),
            PlanDirectory(DatasetLocation.GOAL_PLANS),
            recorded_pull_requests(draft=True),
        )

        with pytest.raises(MilestoneCycleError):
            path.milestones

    def test_milestones_in_order_have_no_circle(self):
        """
        The dataset's milestone goal has none.
        """
        path = milestone_path_with(recorded_pull_requests(draft=True))

        assert MilestoneMap.from_path(path).circle() == ()
