"""
Tests for basstler.plan.done_check and the ``basstler goal`` commands that record a step
as done.
"""

from __future__ import annotations
from pathlib import Path
import pytest
import yaml
from basstler.plan.dependencies import PlanDirectory
from basstler.plan.done_check import (
    DoneChecker,
    DoneCheckOutcome,
    FinishedStep,
)
from basstler.plan.exceptions import (
    InvalidCommands,
    PlanValidationError,
)
from basstler.plan.goal_path import GoalCommandName
from basstler.plan.model import ItemStatus
from basstler.plan.validation import PlanValidator
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.manifest_builders import manifest_item, minimal_plan
from basstler_testing.plan.goal_path_fixtures import step_of
from basstler_testing.plan.owner_steps_fixtures import (
    GOAL,
    PLAN_ID,
    StepId,
    owner_item,
    path_with,
    reference_of,
)
from basstler_testing.plan.done_check_fixtures import (
    RecordedExitStatus,
)
from basstler.text_file import TextFile


class TestDeclaringADoneCheck:
    """
    ``done_when`` holds the arguments of the basstler command that proves an item done.
    """

    def test_an_item_carries_its_done_check(
        self, owner_step_plan_directory: PlanDirectory
    ):
        """
        The manifest's arguments are read onto the item.
        """
        manifest = yaml.safe_load(
            TextFile(DatasetLocation.OWNER_STEP_PLANS / PLAN_ID / "plan.yaml").read()
        )
        (declared,) = [
            entry["done_when"] for entry in manifest["items"] if "done_when" in entry
        ]
        assert owner_item(owner_step_plan_directory).done_when == declared

    def test_a_done_check_that_is_not_a_list_is_refused(self):
        """
        A check written as one string is a validation problem.
        """
        items = [manifest_item("a", done_when="goal path x")]
        with pytest.raises(PlanValidationError) as error:
            PlanValidator(minimal_plan(items=items)).validate()
        assert [type(problem) for problem in error.value.problems] == [InvalidCommands]


class TestWhichChecksRun:
    """
    A check runs only for an unfinished step that waits for nothing.
    """

    def test_a_step_waiting_for_nothing_is_checked(
        self, owner_step_plan_directory: PlanDirectory, tmp_path: Path
    ):
        """
        The step's own arguments are what the runner is asked to run.
        """
        runner = RecordedExitStatus(tmp_path)
        outcomes = DoneChecker(runner).outcomes_of(
            path_with(owner_step_plan_directory, draft=False)
        )
        assert outcomes == [DoneCheckOutcome(reference_of(StepId.OWNER), 0)]
        assert runner.commands_run == [owner_item(owner_step_plan_directory).done_when]

    def test_a_step_still_waiting_is_not_checked(
        self, owner_step_plan_directory: PlanDirectory, tmp_path: Path
    ):
        """
        No check runs while the step's dependency is a draft.
        """
        runner = RecordedExitStatus(tmp_path)
        assert (
            DoneChecker(runner).outcomes_of(
                path_with(owner_step_plan_directory, draft=True)
            )
            == []
        )
        assert runner.commands_run == []

    def test_a_finished_step_is_not_checked(
        self, owner_step_plan_directory: PlanDirectory, tmp_path: Path
    ):
        """
        A step already done is left alone.
        """
        owner_item(owner_step_plan_directory).status = ItemStatus.DONE
        runner = RecordedExitStatus(tmp_path)
        assert (
            DoneChecker(runner).outcomes_of(
                path_with(owner_step_plan_directory, draft=False)
            )
            == []
        )

    @pytest.mark.parametrize(("exit_status", "passed"), [(0, True), (1, False)])
    def test_a_check_passes_exactly_when_it_exits_zero(
        self, exit_status: int, passed: bool
    ):
        """
        Only a zero exit status proves the step done.
        """
        outcome = DoneCheckOutcome(reference_of(StepId.OWNER), exit_status)
        assert outcome.passed is passed


class TestWhatClosesAStep:
    """
    A path names the command that records each step as done.
    """

    def test_a_step_with_a_done_check_is_closed_by_checking_the_goal(
        self, owner_step_plan_directory: PlanDirectory
    ):
        """
        The step's closing command checks its goal.
        """
        step = step_of(
            path_with(owner_step_plan_directory, draft=False),
            reference_of(StepId.OWNER),
        )
        assert step.closing_command == GoalCommandName.CHECK.invocation(GOAL.identifier)

    def test_an_owners_step_without_a_check_is_closed_by_marking_it(
        self, owner_step_plan_directory: PlanDirectory
    ):
        """
        With nothing to check, the owner records the step done by naming it.
        """
        owner_item(owner_step_plan_directory).done_when = []
        reference = reference_of(StepId.OWNER)
        step = step_of(path_with(owner_step_plan_directory, draft=False), reference)
        assert step.closing_command == GoalCommandName.MARK_DONE.invocation(
            reference.text
        )

    def test_a_sessions_step_has_no_closing_command(
        self, owner_step_plan_directory: PlanDirectory
    ):
        """
        A step with a pull request is finished by its merge alone.
        """
        step = step_of(
            path_with(owner_step_plan_directory, draft=False),
            reference_of(StepId.BEFORE_THE_OWNER),
        )
        assert step.closing_command is None

    def test_the_printed_path_names_the_closing_command(
        self, owner_step_plan_directory: PlanDirectory
    ):
        """
        The owner's step ends with the command that records it.
        """
        path = path_with(owner_step_plan_directory, draft=False)
        closing = step_of(path, reference_of(StepId.OWNER)).closing_command
        assert f"      then: {closing}" in path.render().splitlines()


class TestAFinishedStep:
    """
    A step recorded as done is the reference it was built from.
    """

    def test_recording_names_the_item_it_sets(self):
        """
        A finished step is the reference it was built from.
        """
        reference = reference_of(StepId.OWNER)
        assert FinishedStep(reference).reference == reference
