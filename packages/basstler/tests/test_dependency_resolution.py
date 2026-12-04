"""
Tests for how the workspace resolves what it installs: krrood-core from a krrood checkout
while developing, and from the package index in the lock, at the newest versions the lock
names and at the lowest the requirements allow.
"""

from __future__ import annotations

import tomllib
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import pytest
from packaging.requirements import Requirement
from pydantic import Field

from basstler.json_model import ValidatedJSONModel
from basstler.locations import PackageLocation, WorkspaceLocation
from basstler.package_map import Distribution, Workspace
from basstler.text_file import TextFile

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

    LOCK_CHECK = "uv lock --check --no-sources"
    """
    Fails when the lock, resolved without the workspace's sources, is out of date.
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

    LOWEST_ALLOWED = "--no-sources --resolution lowest-direct"
    """
    The lowest version each requirement allows, from the package index alone.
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

    LINT = "lint"
    """
    Checks the code, the formatting and the lock.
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


# %% the workspace's sources


class PathSource(ValidatedJSONModel):
    """
    A ``[tool.uv.sources]`` entry installing a distribution from a directory.
    """

    path: Path
    """
    The directory, relative to the workspace's root.
    """

    editable: bool = False
    """
    Whether the directory is installed in place, so a change to it needs no reinstall.
    """


class KrroodSources(ValidatedJSONModel):
    """
    The workspace's ``[tool.uv.sources]`` entries for krrood's distributions.
    """

    krrood_core: Annotated[PathSource, Field(alias="krrood-core")]
    """
    Where a sync that honours the sources installs krrood-core from.
    """


class UvSettings(ValidatedJSONModel):
    """
    The workspace's ``[tool.uv]`` table.
    """

    sources: KrroodSources
    """
    Its ``sources``.
    """


class ToolSettings(ValidatedJSONModel):
    """
    The workspace's ``[tool]`` table.
    """

    uv: UvSettings
    """
    Its ``uv`` settings.
    """


class WorkspaceMetadata(ValidatedJSONModel):
    """
    The workspace's own ``pyproject.toml``.
    """

    tool: ToolSettings
    """
    Its ``[tool]`` table.
    """


def test_krrood_core_is_installed_from_a_checkout_beside_the_workspace():
    """
    A change spanning both repositories is developed against the krrood checkout.
    """
    root = PackageLocation.SOURCE_TREE.value
    source = WorkspaceMetadata.from_json(
        tomllib.loads(TextFile(root / WorkspaceLocation.METADATA).read())
    ).tool.uv.sources.krrood_core
    checkout = (root / source.path).resolve()

    assert source.editable
    assert checkout.is_relative_to(root.parent.resolve())
    assert not checkout.is_relative_to(root.resolve())


# %% the tests workflow

TESTS = Workflow.read(RepositoryLocation.TESTS_WORKFLOW.value)
"""
The workflow running the lint and the suites on every push.
"""


def test_the_lock_is_checked_against_the_package_index_alone():
    """
    The lock never records the krrood checkout, so a frozen sync installs anywhere.
    """
    assert UvCommand.LOCK_CHECK in [
        step.command for step in TESTS.jobs[WorkflowJobKey.LINT].steps
    ]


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
        for combination in suite_job().matrix_combinations
    } == set(SyncOptions)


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
