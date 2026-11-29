"""
Tests that the suite never reaches the user's own directories.
"""

from __future__ import annotations

import os
from pathlib import Path

from basstler.environment import UserDirectoryVariable

# %% the user's directories


def test_every_user_directory_is_inside_the_tests_own_directory(tmp_path: Path):
    """
    A test, and every hook script it runs, installs and removes systemd units, desktop
    entries and site builds only in its own directory, never in the user's.
    """
    assert [
        variable.directory(os.environ).is_relative_to(tmp_path)
        for variable in UserDirectoryVariable
    ] == [True] * len(UserDirectoryVariable)
