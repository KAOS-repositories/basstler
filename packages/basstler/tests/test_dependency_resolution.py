"""
Tests that the suites run both at the versions the lock names and at the lowest ones the
requirements allow, so every lower bound holds.
"""

from __future__ import annotations

from enum import StrEnum

import pytest
from packaging.requirements import Requirement

from basstler.locations import PackageLocation
from basstler.package_map import Distribution, Workspace

from basstler_testing.constants.paths import RepositoryLocation
from basstler_testing.development_requirements import DevelopmentRequirements
from basstler_testing.workflow_definition import (
    ExpressionDelimiter,
    Workflow,
    WorkflowJob,
)

# %% vocabulary


class UvCommand(StrEnum):
    """
    The uv commands the tests workflow runs.
    """

    SYNC = "uv sync"
    """
    Installs a distribution and what it requires into an environment.
    """


class SyncOptions(StrEnum):
    """
    The ways a run of the suites resolves what it installs.
    """

    LOCKED = "--frozen"
    """
    The versions the lock names, as every install of a release takes.
    """

    LOWEST_ALLOWED = "--resolution lowest-direct"
    """
    The lowest version each requirement allows.
    """


class LowerBoundOperator(StrEnum):
    """
    The version comparisons that keep a requirement above some version.
    """

    AT_LEAST = ">="
    """
    The version named or a later one.
    """

    ABOVE = ">"
    """
    A version later than the one named.
    """

    EQUAL = "=="
    """
    The version named.
    """

    COMPATIBLE = "~="
    """
    The version named or a later one of the same release series.
    """

    IDENTICAL = "==="
    """
    The version named, compared as text.
    """


class WorkflowJobKey(StrEnum):
    """
    The jobs of the tests workflow these tests read, by key.
    """

    SUITE = "test"
    """
    Runs each distribution's tests.
    """


class MatrixVariable(StrEnum):
    """
    The variables of the suite job's matrix these tests read.
    """

    SYNC_OPTIONS = "sync-options"
    """
    How a run of the suites resolves what it installs.
    """

    PYTHON_VERSION = "python-version"
    """
    The interpreter a run of the suites uses.
    """


# %% the tests workflow

TESTS = Workflow.read(RepositoryLocation.TESTS_WORKFLOW.value)
"""
The workflow running the lint and the suites on every push.
"""


def suite_job() -> WorkflowJob:
    """
    :return: The job running each distribution's tests.
    """
    return TESTS.jobs[WorkflowJobKey.SUITE]


def test_the_suites_run_from_the_lock_and_at_the_lowest_versions_allowed():
    """
    A requirement's lower bound is only true if the suites pass at it.
    """
    assert {
        SyncOptions(combination[MatrixVariable.SYNC_OPTIONS])
        for combination in suite_job().matrix_includes
    } == set(SyncOptions)


def test_each_python_version_runs_the_suites_once():
    """
    Each interpreter and each way of resolving is covered by one run, not every pairing.
    """
    versions = [
        combination[MatrixVariable.PYTHON_VERSION]
        for combination in suite_job().matrix_includes
    ]

    assert len(versions) == len(set(versions))


def test_each_run_syncs_with_its_own_options():
    """
    The options its matrix combination names reach the sync of every distribution.
    """
    options = (
        f"{ExpressionDelimiter.OPENING} matrix.{MatrixVariable.SYNC_OPTIONS} "
        f"{ExpressionDelimiter.CLOSING}"
    )

    assert any(
        f"{UvCommand.SYNC} {options}" in (step.command or "")
        for step in suite_job().steps
    )


# %% lower bounds

WORKSPACE = Workspace(PackageLocation.SOURCE_TREE.value)
"""
This checkout's workspace.
"""


def has_lower_bound(requirement: Requirement) -> bool:
    """
    :param requirement: A requirement.
    :return: Whether it excludes every version below some version.
    """
    return any(
        specifier.operator in set(LowerBoundOperator)
        for specifier in requirement.specifier
    )


@pytest.mark.parametrize(
    "directory",
    [WORKSPACE.root, *WORKSPACE.package_directories],
    ids=lambda directory: directory.relative_to(WORKSPACE.root).as_posix(),
)
def test_every_library_the_tests_need_has_a_lower_bound(directory):
    """
    The run at the lowest versions allowed installs, for an unbounded requirement, a
    release so old it no longer builds.
    """
    requirements = (
        Requirement(specifier)
        for specifier in DevelopmentRequirements.read(
            directory
        ).dependency_groups.development
    )

    assert [
        str(requirement)
        for requirement in requirements
        if requirement.name not in set(Distribution)
        and not has_lower_bound(requirement)
    ] == []
