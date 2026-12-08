"""
The Task Scheduler task that keeps the locally served plan site running on Windows.
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Self

from basstler.class_property import classproperty
from basstler.environment import OperatingSystemVariable, UserDirectoryVariable
from basstler.github.release_version import ReleaseVersion
from basstler.json_model import ValidatedJSONModel
from basstler.plan_site.locations import LogonTaskLocation, SiteTemplate
from basstler.plan_site.user_service import UserService
from basstler.render_common import TemplatePage
from basstler.text_file import TextFile

TASK_IS_RUNNING = "267009"
"""
The last result the Task Scheduler reports for a task that runs now
(``SCHED_S_TASK_RUNNING``).
"""

# %% the words of the programs called


class ScheduledTaskWord(StrEnum):
    """
    The words :attr:`LogonTaskService.controller` is called with.
    """

    CREATE = "/Create"
    END = "/End"
    RUN = "/Run"
    QUERY = "/Query"
    TASK_NAME = "/TN"
    DEFINITION = "/XML"
    REPLACE_EXISTING = "/F"
    FORMAT = "/FO"
    COMMA_SEPARATED = "CSV"
    EVERY_PROPERTY = "/V"
    NO_HEADER = "/NH"


class QueriedTaskColumn(IntEnum):
    """
    The columns of a task queried with :attr:`ScheduledTaskWord.EVERY_PROPERTY`, by
    position.
    """

    LAST_RESULT = 6
    """
    The result code of the task's last run, or that it still runs.
    """


class ConsoleHostWord(StrEnum):
    """
    The words that run a console program with no window, so neither it nor the programs
    it starts ever show one.
    """

    PROGRAM = "conhost.exe"
    HEADLESS = "--headless"


# %% the record of the installed task


class InstalledLogonTask(ValidatedJSONModel):
    """
    What a registered task was installed with, kept because the task's own command line
    does not split back into the words it was made from.
    """

    command: tuple[str, ...]
    """
    The words of the command the task runs.
    """

    release: ReleaseVersion | None = None
    """
    The basstler release the command serves, ``None`` when not known.
    """


# %% the task


@dataclass(frozen=True)
class LogonTaskService(UserService):
    """
    A Task Scheduler task running the command, without a window, from the time the user
    logs on to Windows.
    """

    directory: Path
    """
    Where the task's definition and the record of what installed it are kept.
    """

    account: str
    """
    The Windows account whose logon starts the task, as ``<domain>\\<user>``.
    """

    task_name: str = LogonTaskLocation.DEFINITION.stem
    """
    The name the Task Scheduler lists the task under.
    """

    @classproperty
    def controller(cls) -> str:
        return "schtasks"

    @classmethod
    def for_current_user(
        cls,
        command: tuple[str, ...],
        release: ReleaseVersion | None = None,
        environment: Mapping[str, str] = os.environ,
    ) -> Self:
        """
        :return: The task of the account *environment* names, kept in the user's own
            configuration directory.
        """
        return cls(
            command,
            UserDirectoryVariable.CONFIGURATION_HOME.directory(environment)
            / LogonTaskLocation.DIRECTORY,
            f"{environment[OperatingSystemVariable.WINDOWS_USER_DOMAIN]}\\"
            f"{environment[OperatingSystemVariable.WINDOWS_USER_NAME]}",
            release=release,
        )

    @classmethod
    def installed_for_current_user(
        cls, environment: Mapping[str, str] = os.environ
    ) -> Self | None:
        service = cls.for_current_user((), environment=environment)
        installed = service.read_record()
        if installed is None:
            return None
        return replace(service, command=installed.command, release=installed.release)

    @property
    def definition_path(self) -> Path:
        """
        The task as the Task Scheduler registers it.
        """
        return self.directory / LogonTaskLocation.DEFINITION

    @property
    def record_path(self) -> Path:
        """
        The record of what the registered task was installed with.
        """
        return self.directory / LogonTaskLocation.RECORD

    def render(self) -> str:
        """
        :return: The task's definition, in the Task Scheduler's schema and in ASCII
            alone, which reads the same in whichever encoding the file is taken to be.
        """
        definition = TemplatePage.render_named_template(
            SiteTemplate.LOGON_TASK.name,
            account=self.account,
            program=ConsoleHostWord.PROGRAM,
            arguments=subprocess.list2cmdline(
                [ConsoleHostWord.HEADLESS, *self.command]
            ),
        ).strip()
        return definition.encode("ascii", "xmlcharrefreplace").decode("ascii")

    def read_record(self) -> InstalledLogonTask | None:
        """
        :return: What the registered task was installed with, ``None`` when no task was
            installed.
        """
        if not self.record_path.is_file():
            return None
        return InstalledLogonTask.from_json(
            json.loads(TextFile(self.record_path).read())
        )

    def installed_command(self) -> tuple[str, ...] | None:
        installed = self.read_record()
        return None if installed is None else installed.command

    def is_active(self) -> bool:
        answer = self.ask_controller(
            ScheduledTaskWord.QUERY,
            ScheduledTaskWord.TASK_NAME,
            self.task_name,
            ScheduledTaskWord.FORMAT,
            ScheduledTaskWord.COMMA_SEPARATED,
            ScheduledTaskWord.EVERY_PROPERTY,
            ScheduledTaskWord.NO_HEADER,
        )
        if answer is None or answer.returncode != 0:
            return False
        return any(
            row[QueriedTaskColumn.LAST_RESULT] == TASK_IS_RUNNING
            for row in csv.reader(answer.stdout.splitlines())
            if len(row) > QueriedTaskColumn.LAST_RESULT
        )

    def write_definition(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        TextFile(self.definition_path).write(f"{self.render()}\n")
        TextFile(self.record_path).write(
            json.dumps(InstalledLogonTask(self.command, self.release).to_json())
        )

    def starting_steps(self) -> tuple[tuple[str, ...], ...]:
        named = (ScheduledTaskWord.TASK_NAME, self.task_name)
        return (
            (
                ScheduledTaskWord.CREATE,
                *named,
                ScheduledTaskWord.DEFINITION,
                str(self.definition_path),
                ScheduledTaskWord.REPLACE_EXISTING,
            ),
            (ScheduledTaskWord.END, *named),
            (ScheduledTaskWord.RUN, *named),
        )
