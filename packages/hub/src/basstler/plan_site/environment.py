"""
The environment variables the plan site reads.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path

from basstler.locations import BasstlerShellVariable


class SiteBasstlerVariable(BasstlerShellVariable):
    """
    The shell configuration's variables the plan site reads.
    """

    PYTHON = "BASSTLER_PYTHON"
    """
    The interpreter whose environment holds this package, for running its modules.
    """


class UserDirectoryVariable(StrEnum):
    """
    The variables naming a user's own directories, each with a default under the home
    directory.
    """

    CONFIGURATION_HOME = "XDG_CONFIG_HOME"
    """
    Where programs read the user's configuration from, ``~/.config`` when unset.
    """

    DATA_HOME = "XDG_DATA_HOME"
    """
    Where programs keep the user's data, desktop entries included; ``~/.local/share``
    when unset.
    """

    CACHE_HOME = "XDG_CACHE_HOME"
    """
    Where programs keep what they can build again, ``~/.cache`` when unset.
    """

    def directory(self, environment: Mapping[str, str]) -> Path:
        """
        :param environment: The environment that may set this variable.
        :return: The directory it names, or its default when it is unset or empty.
        """
        named = environment.get(self)
        if named:
            return Path(named)
        match self:
            case UserDirectoryVariable.CONFIGURATION_HOME:
                return Path.home() / ".config"
            case UserDirectoryVariable.DATA_HOME:
                return Path.home() / ".local" / "share"
            case UserDirectoryVariable.CACHE_HOME:
                return Path.home() / ".cache"


class ProgramSearchVariable(StrEnum):
    """
    The variable naming where executables are found.
    """

    SEARCH_PATH = "PATH"
    """
    The directories executables are found in.
    """
