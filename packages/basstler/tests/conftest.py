"""
The shared fixtures this distribution's tests use.
"""

from __future__ import annotations

from basstler_testing.fixtures import (
    package_environment_of_the_suite,
    python3_directory,
    running_shell_process_id,
    stub_bin,
)
from basstler_testing.maintenance.forked_scratch_repository import forked
from basstler_testing.repository_fixtures import (
    scratch_repository,
)

# %% the fixtures pytest finds here

__all__ = [
    "forked",
    "package_environment_of_the_suite",
    "python3_directory",
    "running_shell_process_id",
    "scratch_repository",
    "stub_bin",
]
