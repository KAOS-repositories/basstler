"""
Tests for the board workflows: basstler's reusable board update, and the workflow a
private repository calls it from.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.github.basstler_project import BasstlerWorkflowInput
from basstler.github.workflows import TriggerEvent
from basstler.github import workflows as github_workflows
import basstler.plan_site.plan_board
from basstler.plan_site.locations import SiteWorkflowLocation
from basstler.plan_site.plan_board import BoardCommand
from basstler.plan_site.workflows import (
    BoardInput,
    BoardWorkflow,
    MergeWorkflow,
    PlanSiteJob,
    WorkflowFile,
)
from basstler.shell_configuration import PersonalNotesSetting
from basstler.text_file import TextFile
from basstler.upstream_reviews.action.branch import BasstlerSource

from basstler_testing.constants.paths import RepositoryLocation
from basstler_testing.workflow_definition import Workflow

# %% the reusable update

BRANCH_OR_TAG = "v1.2.3"
"""
The basstler release the caller under test runs.
"""


@pytest.fixture
def update_workflow() -> Workflow:
    """
    The parsed reusable board update.
    """
    return Workflow.read(RepositoryLocation.PLAN_BOARD_UPDATE_WORKFLOW)


@pytest.fixture
def caller() -> BoardWorkflow:
    """
    The workflow a private repository with the default notes branch calls it from.
    """
    return BoardWorkflow(BRANCH_OR_TAG, PersonalNotesSetting.BRANCH.default)


def test_the_update_is_a_reusable_workflow(update_workflow: Workflow):
    """
    The update runs only when another workflow calls it.
    """
    assert update_workflow.triggers == {TriggerEvent.WORKFLOW_CALL}


def test_the_update_requires_every_input_the_caller_passes(
    update_workflow: Workflow, caller: BoardWorkflow
):
    """
    The caller passes exactly the inputs the update declares, each required.
    """
    called = WorkflowFile.from_yaml(caller.text).jobs[PlanSiteJob.BOARD]

    assert update_workflow.called_inputs == {name: True for name in called.inputs}


def test_the_update_rewrites_the_boards_of_the_calling_repository(
    update_workflow: Workflow,
):
    """
    The update's last step runs the board command on the calling repository.
    """
    (job,) = update_workflow.jobs.values()

    assert job.steps[-1].command.splitlines()[1].split()[:5] == [
        "python",
        "-m",
        basstler.plan_site.plan_board.__spec__.name,
        BoardCommand.UPDATE,
        '"${GITHUB_REPOSITORY}"',
    ]


# %% the caller


def test_the_caller_leaves_plan_saves_to_sessions(caller: BoardWorkflow):
    """
    No push starts the caller: a session's hooks rewrite the boards when a plan changes.
    """
    assert WorkflowFile.from_yaml(caller.text).pushed_branches == []


def test_the_caller_runs_when_a_pull_request_changes_state(
    caller: BoardWorkflow, tmp_path: Path
):
    """
    The caller starts on the same pull request changes the site's merge workflow does.
    """
    path = tmp_path / caller.location.name
    TextFile(path).write(caller.text)

    trigger = github_workflows.Workflow.at(path).trigger(
        TriggerEvent.PULL_REQUEST_TARGET
    )

    assert trigger.activity_types == frozenset(MergeWorkflow.pull_request_activities)


def test_the_caller_calls_the_update_at_its_release(caller: BoardWorkflow):
    """
    The caller calls basstler's update at the release it names, with its notes branch.
    """
    job = WorkflowFile.from_yaml(caller.text).jobs[PlanSiteJob.BOARD]

    assert (job.called_workflow, job.inputs) == (
        f"{BasstlerSource.REPOSITORY}/"
        f"{SiteWorkflowLocation.PLAN_BOARD_UPDATE.as_posix()}@{BRANCH_OR_TAG}",
        {
            BasstlerWorkflowInput.BRANCH_OR_TAG: BRANCH_OR_TAG,
            BoardInput.NOTES_BRANCH: caller.notes_branch,
        },
    )
