"""
The systemd user unit that keeps the locally served plan site running.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from basstler.environment import OperatingSystemVariable
from basstler.plan_site.environment import UserDirectoryVariable
from basstler.plan_site.exceptions import UserServiceInstallError
from basstler.plan_site.locations import SiteTemplate, UserServiceLocation
from basstler.render_common import TemplatePage
from basstler.text_file import TextFile

SYSTEMCTL = "systemctl"
"""
The command that controls systemd's units.
"""

# %% the unit


class SystemctlWord(StrEnum):
    """
    The words :data:`SYSTEMCTL` is called with.
    """

    USER = "--user"
    DAEMON_RELOAD = "daemon-reload"
    ENABLE = "enable"
    RESTART = "restart"
    IS_ACTIVE = "is-active"


class UnitSetting(StrEnum):
    """
    The settings of the unit's service section that are read back.
    """

    START_COMMAND = "ExecStart"
    """
    The command the unit runs.
    """


@dataclass(frozen=True)
class SystemdUserService:
    """
    A user unit running one command from the time the user logs in.
    """

    command: tuple[str, ...]
    """
    The words of the command the unit runs.
    """

    unit_directory: Path
    """
    Where systemd reads the user's units from.
    """

    search_path: str
    """
    The ``PATH`` the command runs with, which has to find ``git`` and ``gh``.
    """

    unit_name: str = UserServiceLocation.PLAN_SITE_UNIT.name
    """
    The unit's file name.
    """

    @classmethod
    def for_current_user(
        cls, command: tuple[str, ...], environment: Mapping[str, str] = os.environ
    ) -> SystemdUserService:
        """
        :param command: The words of the command the unit runs.
        :param environment: The environment naming the user's directories.
        :return: The unit in the user's own configuration directory, running with this
            process's ``PATH``.
        """
        return cls(
            command,
            UserDirectoryVariable.CONFIGURATION_HOME.directory(environment)
            / UserServiceLocation.UNIT_DIRECTORY,
            environment.get(OperatingSystemVariable.EXECUTABLE_SEARCH_PATH, os.defpath),
        )

    @property
    def unit_path(self) -> Path:
        """
        The unit's file.
        """
        return self.unit_directory / self.unit_name

    def render(self) -> str:
        """
        :return: The unit file's text.
        """
        return TemplatePage.render_named_template(
            SiteTemplate.USER_SERVICE.name,
            environment=self.quoted(
                f"{OperatingSystemVariable.EXECUTABLE_SEARCH_PATH}={self.search_path}"
            ),
            start_command_setting=UnitSetting.START_COMMAND,
            command=" ".join(
                self.quoted(word).replace("$", "$$") for word in self.command
            ),
        ).strip()

    @staticmethod
    def quoted(word: str) -> str:
        """
        :param word: One word of a unit's setting.
        :return: The word as systemd reads it back unchanged.
        """
        escaped = word.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
        return f'"{escaped}"'

    def installed_command(self) -> tuple[str, ...] | None:
        """
        :return: The words of the command the installed unit runs, ``None`` when no unit
            is installed.
        """
        if not self.unit_path.is_file():
            return None
        prefix = f"{UnitSetting.START_COMMAND}="
        line = next(
            line
            for line in TextFile(self.unit_path).read().splitlines()
            if line.startswith(prefix)
        )
        return tuple(
            word.replace("$$", "$").replace("%%", "%")
            for word in shlex.split(line.removeprefix(prefix))
        )

    def is_active(self) -> bool:
        """
        :return: Whether systemd runs the unit now; ``False`` without systemd.
        """
        systemctl = shutil.which(SYSTEMCTL)
        if systemctl is None:
            return False
        completed = subprocess.run(
            [systemctl, SystemctlWord.USER, SystemctlWord.IS_ACTIVE, self.unit_name],
            capture_output=True,
            encoding="utf-8",
        )
        return completed.returncode == 0

    def install(self) -> None:
        """
        Write the unit, enable it and start it anew.

        :raises UserServiceInstallError: If there is no systemd or it refuses.
        """
        systemctl = shutil.which(SYSTEMCTL)
        if systemctl is None:
            raise UserServiceInstallError(f"{SYSTEMCTL} is not on PATH")
        self.unit_directory.mkdir(parents=True, exist_ok=True)
        TextFile(self.unit_path).write(f"{self.render()}\n")
        for words in (
            (SystemctlWord.DAEMON_RELOAD,),
            (SystemctlWord.ENABLE, self.unit_name),
            (SystemctlWord.RESTART, self.unit_name),
        ):
            completed = subprocess.run(
                [systemctl, SystemctlWord.USER, *words],
                capture_output=True,
                encoding="utf-8",
            )
            if completed.returncode != 0:
                raise UserServiceInstallError(completed.stderr.strip())
