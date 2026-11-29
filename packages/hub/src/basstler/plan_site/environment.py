"""
The environment variables the plan site reads.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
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


@dataclass(frozen=True)
class UserDirectorySpecification:
    """
    A variable naming one of the user's own directories, and where that directory is
    when it is unset.
    """

    variable: str
    """
    The environment variable's name.
    """

    default_under_home: Path
    """
    The directory when the variable is unset or empty, relative to the home directory.
    """

    def directory(self, environment: Mapping[str, str]) -> Path:
        """
        :param environment: The environment that may set :attr:`variable`.
        :return: The directory it names, or its default.
        """
        named = environment.get(self.variable)
        if named:
            return Path(named)
        return Path.home() / self.default_under_home


class UserDirectoryVariable(UserDirectorySpecification, Enum):
    """
    The variables naming a user's own directories, as the XDG Base Directory
    specification defines them.
    """

    CONFIGURATION_HOME = "XDG_CONFIG_HOME", Path(".config")
    """
    Where programs read the user's configuration from.
    """

    DATA_HOME = "XDG_DATA_HOME", Path(".local") / "share"
    """
    Where programs keep the user's data, desktop entries included.
    """

    CACHE_HOME = "XDG_CACHE_HOME", Path(".cache")
    """
    Where programs keep what they can build again.
    """
