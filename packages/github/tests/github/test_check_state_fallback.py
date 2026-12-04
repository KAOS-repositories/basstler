"""
Tests for reading a commit's CI from its workflow runs when its check runs are refused.
"""

from __future__ import annotations

import json
from http import HTTPStatus
from pathlib import Path

import pytest

from basstler.github.exceptions import GitHubRequestFailed
from basstler.github.repository import Repository
from basstler.github.repository_access import CommitReport, GitHubRepository
from basstler.github.run_listing import RunListing
from basstler.github.states import CombinedCheckState
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation, RecordedCommitChecks
from basstler_testing.github.commit_reports import commit_report_path
from basstler_testing.github.recorded_client import RecordedGitHubClient

COMMIT = "5885cc06f4c9408bb3bb0bb5e8d7abd976856b9c"
"""
The commit whose CI is read, the one the recorded workflow runs ran on.
"""

REPOSITORY = Repository.parse("an-owner/a-repository")
"""
The repository the commit is in.
"""

# %% a repository whose check runs are refused


def a_repository_refusing_check_runs(
    workflow_runs: Path | None,
    refusal: HTTPStatus = HTTPStatus.FORBIDDEN,
    statuses: Path = RecordedCommitChecks.NO_STATUSES,
) -> GitHubRepository:
    """
    :param workflow_runs: The recorded workflow run listing of :data:`COMMIT`, ``None``
        when that listing is refused too.
    :param refusal: What GitHub answers every read it has no recording for.
    :param statuses: The recorded commit statuses of :data:`COMMIT`.
    :return: A repository client whose every check-run listing is refused.
    """
    client = RecordedGitHubClient(refusal=refusal)
    repository = GitHubRepository(REPOSITORY, client)
    client.pages = {
        commit_report_path(repository, COMMIT, CommitReport.STATUS): [
            json.loads(TextFile(statuses).read())
        ]
    }
    if workflow_runs is not None:
        client.responses = {
            RunListing.commit_path(REPOSITORY, COMMIT): json.loads(
                TextFile(workflow_runs).read()
            )
        }
    return repository


# %% reading the workflow runs instead


@pytest.mark.parametrize(
    ("workflow_runs", "state"),
    [
        (RecordedCommitChecks.EVERY_WORKFLOW_RUN_PASSED, CombinedCheckState.SUCCESS),
        (RecordedCommitChecks.ONE_WORKFLOW_RUN_FAILING, CombinedCheckState.FAILURE),
        (RecordedCommitChecks.ONE_WORKFLOW_RUN_RUNNING, CombinedCheckState.PENDING),
        (DatasetLocation.WORKFLOW_RUNS_NONE, CombinedCheckState.NOT_REPORTED),
    ],
    ids=["passed", "one-failing", "one-running", "none"],
)
def test_refused_check_runs_read_the_workflow_runs(
    workflow_runs: Path, state: CombinedCheckState
):
    """
    A commit whose check runs are refused gets the verdict over its workflow runs.
    """
    assert a_repository_refusing_check_runs(workflow_runs).check_state(COMMIT) is state


def test_only_the_latest_run_of_a_workflow_counts():
    """
    A run a later run of the same workflow superseded does not decide the verdict.
    """
    repository = a_repository_refusing_check_runs(
        RecordedCommitChecks.WORKFLOW_RUN_CANCELLED_THEN_PASSED
    )

    assert repository.check_state(COMMIT) is CombinedCheckState.SUCCESS


def test_the_commit_statuses_count_beside_the_workflow_runs():
    """
    A commit status that errored decides the verdict over passing workflow runs.
    """
    repository = a_repository_refusing_check_runs(
        RecordedCommitChecks.EVERY_WORKFLOW_RUN_PASSED,
        statuses=RecordedCommitChecks.ONE_STATUS_ERRORING,
    )

    assert repository.check_state(COMMIT) is CombinedCheckState.ERROR


def test_a_token_reading_neither_leaves_the_state_unreported():
    """
    A commit whose workflow runs are refused too has no verdict reported.
    """
    repository = a_repository_refusing_check_runs(None)

    assert repository.check_state(COMMIT) is CombinedCheckState.NOT_REPORTED


def test_check_runs_refused_for_another_reason_still_fail():
    """
    Only a refused credential falls back; any other failure is raised.
    """
    repository = a_repository_refusing_check_runs(
        RecordedCommitChecks.EVERY_WORKFLOW_RUN_PASSED, HTTPStatus.NOT_FOUND
    )

    with pytest.raises(GitHubRequestFailed) as raised:
        repository.check_state(COMMIT)

    assert raised.value.status == HTTPStatus.NOT_FOUND


def test_workflow_runs_failing_for_another_reason_still_fail():
    """
    A workflow run listing that fails other than by a refused credential is raised.
    """
    client = RecordedGitHubClient(
        refusal=HTTPStatus.FORBIDDEN,
        path_refusals={
            RunListing.commit_path(REPOSITORY, COMMIT): HTTPStatus.INTERNAL_SERVER_ERROR
        },
    )
    repository = GitHubRepository(REPOSITORY, client)
    client.pages = {
        commit_report_path(repository, COMMIT, CommitReport.STATUS): [
            json.loads(TextFile(RecordedCommitChecks.NO_STATUSES).read())
        ]
    }

    with pytest.raises(GitHubRequestFailed) as raised:
        repository.check_state(COMMIT)

    assert raised.value.status == HTTPStatus.INTERNAL_SERVER_ERROR
