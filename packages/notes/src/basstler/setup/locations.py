"""
The files and directories the personal-notes setup names.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from basstler.environment import UserDirectoryVariable
from basstler.locations import (
    PathEnumeration,
    PluginFile,
    PluginLocation,
    PluginSkillLocation,
)


class SetupPluginLocation(PluginFile):
    """
    The plugin's scripts the setup runs or names, relative to the plugin's root.
    """

    SETUP_CHECK_SCRIPT = PluginLocation.HOOKS / "check-setup.sh"
    """
    Reports, one row per prerequisite, what the personal-notes setup still lacks.
    """

    GIT_IDENTITY_SAVING_SCRIPT = PluginLocation.HOOKS / "save-git-identity.sh"
    """
    Saves the user's git identity to the personal-notes branch.
    """


class SetupPluginSkillLocation(PluginFile):
    """
    The files of the plugin's skills the setup reads, relative to the plugin's root.
    """

    STARTER_NOTES = (
        PluginSkillLocation.SKILLS / "setup-personal-notes" / "starter-notes.md"
    )
    """
    The conventions a new personal-notes file can be seeded with.
    """


class SetupUserDataLocation(PathEnumeration):
    """
    The files the setup keeps in the user's data directory, relative to it.
    """

    FEATURE_TIPS = Path("basstler") / "feature-tips.json"
    """
    The new features' hints, in the form Claude Code reads extra spinner tips from.
    """

    def under_data_directory(self, environment: Mapping[str, str]) -> Path:
        """
        :param environment: The environment that may name the user's data directory.
        :return: The file's path in that directory.
        """
        return UserDirectoryVariable.DATA_HOME.directory(environment) / self
