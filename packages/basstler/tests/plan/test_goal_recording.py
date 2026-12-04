"""
Tests for the ``basstler goal`` commands that record a step on the notes remote, which run
the plugin's plan saving and the whole command tree.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.plan.dependencies import PlanDirectory
from basstler.plan.done_check import BasstlerCommandRunner
from basstler.plan.exceptions import StepReferenceWithoutPlanError
from basstler.plan.goal_command import (
    GoalExitCode,
    check_steps,
    mark_done,
    record_pushes_done,
)
from basstler.plan.goal_path import GoalCommandName
from basstler.plan.done_check import DoneChecker
from basstler.plan.model import ManifestKey

from basstler_testing.plan.done_check_fixtures import (
    RecordedExitStatus,
    is_recorded_done,
    published_manifest,
)
from basstler_testing.plan.owner_steps_fixtures import (
    StepId,
    owner_item,
    path_with,
    reference_of,
)
from basstler_testing.plan.pushes_done_dependencies_fixtures import FINAL_COMMIT
from basstler_testing.scratch_repository import ScratchRepository

# %% the command tree


class TestTheCheckRunner:
    """
    The runner runs basstler's own commands and reports how each exits.
    """

    @pytest.mark.parametrize(
        ("arguments", "succeeds"),
        [([GoalCommandName.GROUP, "--help"], True), (["no-such-command"], False)],
    )
    def test_the_runner_reports_how_a_basstler_command_exits(
        self, tmp_path: Path, arguments: list[str], succeeds: bool
    ):
        """
        A command basstler has exits zero, and one it lacks does not.
        """
        exit_status = BasstlerCommandRunner(tmp_path).exit_status_of(arguments)
        assert (exit_status == 0) is succeeds


# %% recording a step as done


class TestRecordingAStepAsDone:
    """
    A step is set to done on the notes remote by a passing check or its owner's word.
    """

    def test_a_passing_check_marks_the_step_done(
        self,
        owner_step_repository: ScratchRepository,
        owner_step_plan_directory: PlanDirectory,
    ):
        """
        After a check that exits zero the notes remote records the step done.
        """
        runner = RecordedExitStatus(owner_step_repository.project_root)
        exit_code = check_steps(
            path_with(owner_step_plan_directory, draft=False), DoneChecker(runner)
        )
        assert exit_code is GoalExitCode.SUCCESS
        assert is_recorded_done(owner_step_repository, StepId.OWNER)

    def test_a_failing_check_leaves_the_step_as_it_was(
        self,
        owner_step_repository: ScratchRepository,
        owner_step_plan_directory: PlanDirectory,
    ):
        """
        After a check that exits non-zero the step keeps its status.
        """
        runner = RecordedExitStatus(owner_step_repository.project_root, exit_status=1)
        exit_code = check_steps(
            path_with(owner_step_plan_directory, draft=False), DoneChecker(runner)
        )
        assert exit_code is GoalExitCode.STEP_NOT_DONE
        assert (
            published_manifest(owner_step_repository).item_named(StepId.OWNER).status
            is owner_item(owner_step_plan_directory).status
        )

    def test_the_owner_marks_a_step_done_by_naming_it(
        self, owner_step_repository: ScratchRepository
    ):
        """
        ``mark-done`` records the named step done on the notes remote.
        """
        assert mark_done(reference_of(StepId.OWNER).text) is GoalExitCode.SUCCESS
        assert is_recorded_done(owner_step_repository, StepId.OWNER)

    def test_a_step_named_without_its_plan_is_refused(
        self, owner_step_repository: ScratchRepository
    ):
        """
        A bare item id names no step.
        """
        with pytest.raises(StepReferenceWithoutPlanError):
            mark_done(StepId.OWNER)


# %% recording that pushes are done


class TestRecordingThatPushesAreDone:
    """
    ``goal pushes-done`` records an item's last push on the notes remote.
    """

    def test_the_last_push_is_recorded_on_the_item(
        self, owner_step_repository: ScratchRepository
    ):
        """
        The named item carries the commit its pushes ended at.
        """
        step = reference_of(StepId.BEFORE_THE_OWNER)
        assert record_pushes_done(step.text, FINAL_COMMIT) is GoalExitCode.SUCCESS
        item = published_manifest(owner_step_repository).item_named(
            StepId.BEFORE_THE_OWNER
        )
        assert item.content[ManifestKey.PUSHES_DONE_AT.key] == FINAL_COMMIT

    def test_a_step_named_without_its_plan_is_refused(
        self, owner_step_repository: ScratchRepository
    ):
        """
        A bare item id names no step.
        """
        with pytest.raises(StepReferenceWithoutPlanError):
            record_pushes_done(StepId.BEFORE_THE_OWNER, FINAL_COMMIT)
