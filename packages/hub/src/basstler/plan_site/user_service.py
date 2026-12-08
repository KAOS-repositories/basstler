"""
The service that keeps the locally served plan site running from every login, and the
systemd user unit that is one.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from typing import Self

from basstler.class_property import classproperty
from basstler.environment import OperatingSystemVariable
from basstler.github.release_version import ReleaseVersion
from basstler.environment import UserDirectoryVariable
from basstler.plan_site.exceptions import UserServiceInstallError
from basstler.plan_site.locations import SiteTemplate, UserServiceLocation
from basstler.render_common import TemplatePage
from basstler.text_file import TextFile

# %% the service


@dataclass(frozen=True)
class UserService(ABC):
    """
    One command the user's own login keeps running, installed through the program
    that controls such services on this computer.
    """

    command: tuple[str, ...]
    """
    The words of the command the service runs.
    """

    release: ReleaseVersion | None = field(default=None, kw_only=True)
    """
    The basstler release the command serves, ``None`` when not known.
    """

    @classproperty
    @abstractmethod
    def controller(cls) -> str:
        """
        The program that installs, starts and reports on services of this kind.
        """

    @classmethod
    @abstractmethod
    def for_current_user(
        cls,
        command: tuple[str, ...],
        release: ReleaseVersion | None = None,
        environment: Mapping[str, str] = os.environ,
    ) -> Self:
        """
        :param command: The words of the command the service runs.
        :param release: The basstler release the command serves.
        :param environment: The environment naming the user and their directories.
        :return: The service as it is installed for the user running this.
        """

    @classmethod
    @abstractmethod
    def installed_for_current_user(
        cls, environment: Mapping[str, str] = os.environ
    ) -> Self | None:
        """
        :param environment: The environment naming the user and their directories.
        :return: The service installed for the user running this, ``None`` when none
            is.
        """

    @abstractmethod
    def installed_command(self) -> tuple[str, ...] | None:
        """
        :return: The words of the command the installed service runs, ``None`` when
            none is installed.
        """

    @abstractmethod
    def is_active(self) -> bool:
        """
        :return: Whether the service runs now; ``False`` without :attr:`controller`.
        """

    @abstractmethod
    def write_definition(self) -> None:
        """
        Write the files :attr:`controller` and a later read of the installed service
        take the service from.
        """

    @abstractmethod
    def starting_steps(self) -> tuple[tuple[str, ...], ...]:
        """
        :return: The words of each call of :attr:`controller` that, in order, start the
            written definition anew and at every login.
        """

    def should_move_to(self, release: ReleaseVersion) -> bool:
        """
        :return: Whether the service serves a release older than *release*, or one not
            recorded, or runs an interpreter that is gone.
        """
        return (
            self.release is None
            or self.release < release
            or not Path(self.command[0]).is_file()
        )

    def ask_controller(self, *words: str) -> subprocess.CompletedProcess[str] | None:
        """
        :param words: What :attr:`controller` is called with.
        :return: How it answered, ``None`` when it is not on ``PATH``.
        """
        program = shutil.which(self.controller)
        if program is None:
            return None
        return subprocess.run([program, *words], capture_output=True, encoding="utf-8")

    def install(self) -> None:
        """
        Write the service's definition, then start it anew and at every login.

        :raises UserServiceInstallError: If there is no :attr:`controller` or it
            refuses.
        """
        missing = UserServiceInstallError(f"{self.controller} is not on PATH")
        if shutil.which(self.controller) is None:
            raise missing
        self.write_definition()
        for words in self.starting_steps():
            answer = self.ask_controller(*words)
            if answer is None:
                raise missing
            if answer.returncode != 0:
                raise UserServiceInstallError((answer.stderr or answer.stdout).strip())


# %% the unit


class SystemctlWord(StrEnum):
    """
    The words :attr:`SystemdUserService.controller` is called with.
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

    ENVIRONMENT = "Environment"
    """
    The environment variable the command runs with.
    """

    RELEASE = "X-BasstlerRelease"
    """
    The basstler release the unit was installed by, which systemd ignores.
    """


@dataclass(frozen=True)
class SystemdUserService(UserService):
    """
    A systemd user unit running the command from the time the user logs in.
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

    @classproperty
    def controller(cls) -> str:
        return "systemctl"

    @classmethod
    def for_current_user(
        cls,
        command: tuple[str, ...],
        release: ReleaseVersion | None = None,
        environment: Mapping[str, str] = os.environ,
    ) -> Self:
        """
        :return: The unit in the user's own configuration directory, running with this
            process's ``PATH``.
        """
        return cls(
            command,
            UserDirectoryVariable.CONFIGURATION_HOME.directory(environment)
            / UserServiceLocation.UNIT_DIRECTORY,
            environment.get(OperatingSystemVariable.EXECUTABLE_SEARCH_PATH, os.defpath),
            release=release,
        )

    @classmethod
    def installed_for_current_user(
        cls, environment: Mapping[str, str] = os.environ
    ) -> Self | None:
        service = cls.for_current_user((), environment=environment)
        command = service.installed_command()
        if command is None:
            return None
        (variable,) = service.installed_words(UnitSetting.ENVIRONMENT)
        release = service.installed_words(UnitSetting.RELEASE)
        return replace(
            service,
            command=command,
            search_path=variable.removeprefix(
                f"{OperatingSystemVariable.EXECUTABLE_SEARCH_PATH}="
            ),
            release=ReleaseVersion.parse(release[0]) if release else None,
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
            environment_setting=UnitSetting.ENVIRONMENT,
            start_command_setting=UnitSetting.START_COMMAND,
            release_setting=UnitSetting.RELEASE,
            release=self.release,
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

    def installed_words(self, setting: UnitSetting) -> tuple[str, ...]:
        """
        :param setting: A setting of the installed unit.
        :return: Its words, quoting and ``%`` escapes undone; none when the unit has no
            such setting.
        """
        prefix = f"{setting}="
        line = next(
            (
                line
                for line in TextFile(self.unit_path).read().splitlines()
                if line.startswith(prefix)
            ),
            prefix,
        )
        return tuple(
            word.replace("%%", "%") for word in shlex.split(line.removeprefix(prefix))
        )

    def installed_command(self) -> tuple[str, ...] | None:
        if not self.unit_path.is_file():
            return None
        return tuple(
            word.replace("$$", "$")
            for word in self.installed_words(UnitSetting.START_COMMAND)
        )

    def is_active(self) -> bool:
        answer = self.ask_controller(
            SystemctlWord.USER, SystemctlWord.IS_ACTIVE, self.unit_name
        )
        return answer is not None and answer.returncode == 0

    def write_definition(self) -> None:
        self.unit_directory.mkdir(parents=True, exist_ok=True)
        TextFile(self.unit_path).write(f"{self.render()}\n")

    def starting_steps(self) -> tuple[tuple[str, ...], ...]:
        return (
            (SystemctlWord.USER, SystemctlWord.DAEMON_RELOAD),
            (SystemctlWord.USER, SystemctlWord.ENABLE, self.unit_name),
            (SystemctlWord.USER, SystemctlWord.RESTART, self.unit_name),
        )
