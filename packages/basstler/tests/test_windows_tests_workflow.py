"""
Tests for the workflow that runs the suite on Windows: that every push to main runs all
of it within the tests the release waits for, and a pull request the tests of each
distribution its changes can affect.
"""

from __future__ import annotations

from basstler import affected_tests
from basstler.github.workflows import (
    ActivityType,
    Job,
    Trigger,
    TriggerEvent,
    Workflow,
)

from basstler_testing.constants.paths import RepositoryLocation

WINDOWS_TESTS = Workflow.at(RepositoryLocation.WINDOWS_TESTS_WORKFLOW.value)
"""
The workflow running the suite on Windows.
"""

PULL_REQUEST_TESTS = Workflow.at(
    RepositoryLocation.WINDOWS_PULL_REQUEST_TESTS_WORKFLOW.value
)
"""
The workflow choosing what a pull request tests on Windows, and running it.
"""

TESTS = Workflow.at(RepositoryLocation.TESTS_WORKFLOW.value)
"""
The workflow whose run on main the release waits for.
"""

PUSH_ONLY = "github.event_name == 'push'"
"""
The condition that runs a job of the tests only for a push, never for a pull request.
"""

DRAFT_SKIP = "!github.event.pull_request.draft"
"""
The condition that runs a job only for a pull request out of draft.
"""

SELECTION_JOB = "select"
"""
The job choosing the distributions a pull request's changes can affect.
"""

SUITE_JOB = "test"
"""
The job running the suite on Windows, in either workflow.
"""


def job_of(workflow: Workflow, identifier: str) -> Job:
    """
    :return: The job of *workflow* under *identifier*.
    """
    (job,) = (job for job in workflow.jobs if job.identifier == identifier)
    return job


# %% a push to main


def calling_job() -> Job:
    """
    :return: The job of the tests that runs this workflow.
    """
    (job,) = (
        job
        for job in TESTS.jobs
        if job.reusable_workflow
        == f"{TESTS.local_reference_prefix}{WINDOWS_TESTS.file_name}"
    )
    return job


def test_the_workflow_can_run_as_a_job_of_another():
    """
    The tests of a push run it as one of their jobs.
    """
    assert TriggerEvent.WORKFLOW_CALL in WINDOWS_TESTS.events


def test_the_tests_of_a_push_run_the_workflow():
    """
    The release waits for the tests of the push, so it never tags a commit Windows
    fails.
    """
    assert PUSH_ONLY in calling_job().condition


def test_a_push_does_not_run_the_workflow_on_its_own():
    """
    The tests of the push already run it, and a second run would cost twice again.
    """
    assert TriggerEvent.PUSH not in WINDOWS_TESTS.events


def test_the_workflow_can_be_started_by_hand():
    """
    A pull request whose changes affect no distribution can still be tested on Windows.
    """
    assert TriggerEvent.WORKFLOW_DISPATCH in WINDOWS_TESTS.events


# %% a pull request


def pull_request_trigger() -> Trigger:
    """
    :return: The pull-request workflow's trigger.
    """
    return PULL_REQUEST_TESTS.trigger(TriggerEvent.PULL_REQUEST)


def test_a_pull_request_runs_the_suite_of_the_windows_workflow():
    """
    A pull request runs the same suite as main, so the two never drift apart.
    """
    assert (
        job_of(PULL_REQUEST_TESTS, SUITE_JOB).reusable_workflow
        == f"{PULL_REQUEST_TESTS.local_reference_prefix}{WINDOWS_TESTS.file_name}"
    )


def test_the_windows_workflow_has_no_pull_request_run_of_its_own():
    """
    Called by the tests of every push, a selection job there would count against their
    job budget on every push, where it never runs.
    """
    assert TriggerEvent.PULL_REQUEST not in WINDOWS_TESTS.events


def test_every_pull_request_runs_the_workflow_whatever_files_it_changes():
    """
    A list of the files Windows treats differently missed new code that did, so the
    workflow decides from the changes themselves instead.
    """
    assert pull_request_trigger().paths == frozenset()


def test_a_pull_request_tests_the_distributions_its_changes_can_affect():
    """
    The selection runs the module that maps changed files to distributions, and the
    suite waits for it.
    """
    workflow_text = PULL_REQUEST_TESTS.path.read_text(encoding="utf-8")

    assert f"python -m {affected_tests.__name__}" in workflow_text
    assert job_of(PULL_REQUEST_TESTS, SUITE_JOB).needs == (SELECTION_JOB,)


def test_a_pull_request_affecting_no_distribution_skips_the_suite():
    """
    The suite runs only when the selection names a distribution, or did not finish.
    """
    assert (
        f"needs.{SELECTION_JOB}.outputs.directories != ''"
        in job_of(PULL_REQUEST_TESTS, SUITE_JOB).condition
    )


def test_a_pull_request_marked_ready_runs_the_workflow():
    """
    Marking a draft ready is a run of its own, so its last draft push is tested too.
    """
    assert pull_request_trigger().activity_types == {
        *ActivityType.pull_request_defaults,
        ActivityType.READY_FOR_REVIEW,
    }


def test_the_suite_skips_a_draft_pull_request():
    """
    A draft keeps changing, so only a pull request ready for review pays for Windows.
    """
    assert [
        DRAFT_SKIP in job_of(PULL_REQUEST_TESTS, identifier).condition
        for identifier in (
            SELECTION_JOB,
            SUITE_JOB,
        )
    ] == [True, True]


# %% speed


def test_the_suite_runs_in_several_shards_at_once():
    """
    One Windows runner takes over half an hour for the suite, so it is split.
    """
    assert (job_of(WINDOWS_TESTS, SUITE_JOB).instances or 0) > 1
