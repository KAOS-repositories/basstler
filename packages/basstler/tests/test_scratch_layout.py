"""
Tests that a run in the scratch layout stays inside it.
"""

from __future__ import annotations

from basstler_testing.constants.environment import ConfigurationVariable
from basstler_testing.scratch_repository import ScratchRepository

# %% the repository releases are read from


def test_a_run_reads_releases_from_the_project_rather_than_from_github(
    scratch_repository: ScratchRepository,
):
    """
    A run that asked basstler's own repository for its releases would reach the network.
    """
    environment = scratch_repository.runner_environment()

    assert environment[ConfigurationVariable.REPOSITORY_URL] == str(
        scratch_repository.project_root
    )
