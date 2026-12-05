"""
Tests for choosing the distributions whose tests a change can affect.
"""

from __future__ import annotations

from pathlib import PurePosixPath

import pytest

from basstler.affected_tests import AffectedDistributions
from basstler.locations import WorkspaceLocation
from basstler.package_map import Distribution, Workspace

from basstler_testing.constants.paths import RepositoryLocation


@pytest.fixture(scope="module")
def affected() -> AffectedDistributions:
    """
    The selection over this repository's own workspace.
    """
    return AffectedDistributions(Workspace(RepositoryLocation.ROOT.value))


def file_of(affected: AffectedDistributions, distribution: Distribution, *parts: str):
    """
    :return: A file of *distribution*, relative to the workspace's root.
    """
    return PurePosixPath(affected.directories[distribution].as_posix(), *parts)


# %% a distribution's own files


def test_a_change_to_a_distributions_code_affects_it_and_every_one_depending_on_it(
    affected: AffectedDistributions,
):
    """
    The plan site's code is imported by the meta package's and the recommender's tests
    too, so all three run.
    """
    changed = file_of(
        affected, Distribution.HUB, WorkspaceLocation.PACKAGE_SOURCE.as_posix(), "a.py"
    )

    assert affected.of_changed_files([changed]) == [
        affected.directories[Distribution.META_PACKAGE],
        affected.directories[Distribution.HUB],
        affected.directories[Distribution.RECOMMENDER],
    ]


def test_a_change_to_a_distributions_tests_affects_only_it(
    affected: AffectedDistributions,
):
    """
    No other distribution runs another's tests.
    """
    changed = file_of(
        affected, Distribution.HUB, WorkspaceLocation.TESTS.as_posix(), "test_a.py"
    )

    assert affected.of_changed_files([changed]) == [
        affected.directories[Distribution.HUB]
    ]


def test_a_change_to_the_foundation_affects_every_distribution_built_on_it(
    affected: AffectedDistributions,
):
    """
    Every distribution but the hatch hook they are built with imports the core.
    """
    changed = file_of(
        affected, Distribution.CORE, WorkspaceLocation.PACKAGE_SOURCE.as_posix(), "a.py"
    )

    assert affected.of_changed_files([changed]) == [
        directory
        for distribution, directory in affected.directories.items()
        if distribution is not Distribution.BUILD
    ]


# %% files outside the distributions


@pytest.mark.parametrize(
    "changed",
    [
        PurePosixPath(WorkspaceLocation.TEST_SUPPORT.as_posix(), "fixtures.py"),
        PurePosixPath(".github", "workflows", "tests.yml"),
        PurePosixPath("plugin", "hooks", "session-start.sh"),
        PurePosixPath(WorkspaceLocation.LOCK.as_posix()),
        PurePosixPath(WorkspaceLocation.TEST_SUPPORT.as_posix(), "notes.md"),
    ],
    ids=str,
)
def test_a_shared_file_affects_every_distribution(
    affected: AffectedDistributions, changed: PurePosixPath
):
    """
    The tests of most distributions read the workflows, the plugin and the shared
    helpers, so a change to any of them runs every distribution's tests.
    """
    assert affected.of_changed_files([changed]) == list(affected.directories.values())


@pytest.mark.parametrize(
    "changed",
    [
        PurePosixPath("docs", "SETUP.md"),
        PurePosixPath("plugin", "skills", "plan-create", "plan-schema.md"),
        PurePosixPath("README.md"),
    ],
    ids=str,
)
def test_prose_outside_the_distributions_affects_none(
    affected: AffectedDistributions, changed: PurePosixPath
):
    """
    No test runs differently on Windows for a change to documentation.
    """
    assert affected.of_changed_files([changed]) == []
