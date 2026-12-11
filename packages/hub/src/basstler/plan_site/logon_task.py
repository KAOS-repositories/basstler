"""
The Task Scheduler task that keeps the locally served plan site running on Windows.
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Self

from basstler.account import Account
from basstler.class_property import classproperty
from basstler.environment import OperatingSystemVariable, UserDirectoryVariable
from basstler.github.release_version import ReleaseVersion
from basstler.json_model import ValidatedJSONModel
from basstler.plan_site import hidden_console
from basstler.plan_site.locations import LogonTaskLocation, SiteTemplate
from basstler.plan_site.user_service import ServedCommand, UserService
from basstler.program_call import ProgramCall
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
    RUN = "/Run"
    QUERY = "/Query"
    TASK_NAME = "/TN"
    DEFINITION = "/XML"
    REPLACE_EXISTING = "/F"
    FORMAT = "/FO"
    COMMA_SEPARATED = "CSV"
    EVERY_PROPERTY = "/V"
    NO_HEADER = "/NH"


class PowerShellWord(StrEnum):
    """
    The words :attr:`SiteTemplate.END_LOGON_TASK` is run with.
    """

    PROGRAM = "powershell"
    NO_PROFILE = "-NoProfile"
    NON_INTERACTIVE = "-NonInteractive"
    EXECUTION_POLICY = "-ExecutionPolicy"
    BYPASS = "Bypass"
    FILE = "-File"
    TASK_NAME = "-TaskName"


class QueriedTaskColumn(IntEnum):
    """
    The columns of a task queried with :attr:`ScheduledTaskWord.EVERY_PROPERTY`, by
    position.
    """

    LAST_RESULT = 6
    """
    The result code of the task's last run, or that it still runs.
    """


class WindowlessInterpreterWord(StrEnum):
    """
    The words that start :mod:`basstler.plan_site.hidden_console` without a console, to
    run the command in one that has no window.
    """

    PROGRAM = "pythonw.exe"
    """
    The interpreter that opens no console, beside the ``python.exe`` it pairs with.
    """

    MODULE = "-m"


# %% the record of the installed task


class InstalledLogonTask(ServedCommand, ValidatedJSONModel):
    """
    What a registered task was installed with, kept because the task's own command line
    does not split back into the words it was made from.
    """


# %% the account


@dataclass(frozen=True)
class WindowsAccount(Account):
    """
    A user's account on a Windows computer or in its domain.
    """

    domain: str
    """
    The domain the account belongs to, the computer's name for a local one.
    """

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> WindowsAccount:
        """
        :param environment: The environment of a process the account runs.
        :return: The account that environment names as logged on.
        """
        return cls(
            environment[OperatingSystemVariable.WINDOWS_USER_NAME],
            environment[OperatingSystemVariable.WINDOWS_USER_DOMAIN],
        )

    def __str__(self) -> str:
        """
        :return: The account as Windows names it, ``<domain>\\<login>``.
        """
        return f"{self.domain}\\{self.login}"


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

    account: WindowsAccount
    """
    The account whose logon starts the task, and that it runs as.
    """

    task_name: str = LogonTaskLocation.DEFINITION.stem
    """
    The name the Task Scheduler lists the task under.
    """

    @classproperty
    def controller(cls) -> str:
        return "schtasks"

    @staticmethod
    def user_directory(environment: Mapping[str, str]) -> Path:
        """
        :param environment: The environment naming the user's directories.
        :return: Where that user's task keeps its files.
        """
        return (
            UserDirectoryVariable.CONFIGURATION_HOME.directory(environment)
            / LogonTaskLocation.DIRECTORY
        )

    @classmethod
    def for_current_user(
        cls,
        command: ProgramCall,
        release: ReleaseVersion | None = None,
        environment: Mapping[str, str] = os.environ,
    ) -> Self:
        """
        :return: The task of the account *environment* names, kept in the user's own
            configuration directory.
        """
        return cls(
            command,
            cls.user_directory(environment),
            WindowsAccount.from_environment(environment),
            release=release,
        )

    @classmethod
    def installed_for_current_user(
        cls, environment: Mapping[str, str] = os.environ
    ) -> Self | None:
        directory = cls.user_directory(environment)
        installed = cls.read_record(directory / LogonTaskLocation.RECORD)
        if installed is None:
            return None
        return cls(
            installed.command,
            directory,
            WindowsAccount.from_environment(environment),
            release=installed.release,
        )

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
            alone, which reads the same in whichever encoding the file is taken to be;
            its action runs the command, a Python interpreter's, without a window and
            ends with the command's exit code.
        """
        windowless = ProgramCall(
            str(
                Path(self.command.program).with_name(WindowlessInterpreterWord.PROGRAM)
            ),
            (
                WindowlessInterpreterWord.MODULE,
                hidden_console.__name__,
                *self.command.words,
            ),
        )
        definition = TemplatePage.render_named_template(
            SiteTemplate.LOGON_TASK.name,
            account=self.account,
            program=windowless.program,
            arguments=subprocess.list2cmdline(windowless.arguments),
        ).strip()
        return definition.encode("ascii", "xmlcharrefreplace").decode("ascii")

    @staticmethod
    def read_record(record_path: Path) -> InstalledLogonTask | None:
        """
        :param record_path: Where a task's record is, if one was installed.
        :return: What that task was installed with, ``None`` when none was installed.
        """
        if not record_path.is_file():
            return None
        return InstalledLogonTask.from_json(json.loads(TextFile(record_path).read()))

    def installed_command(self) -> ProgramCall | None:
        installed = self.read_record(self.record_path)
        return None if installed is None else installed.command

    def running_query(self) -> ProgramCall:
        return self.controller_call(
            ScheduledTaskWord.QUERY,
            ScheduledTaskWord.TASK_NAME,
            self.task_name,
            ScheduledTaskWord.FORMAT,
            ScheduledTaskWord.COMMA_SEPARATED,
            ScheduledTaskWord.EVERY_PROPERTY,
            ScheduledTaskWord.NO_HEADER,
        )

    def answers_running(self, answer: subprocess.CompletedProcess[str]) -> bool:
        return answer.returncode == 0 and any(
            row[QueriedTaskColumn.LAST_RESULT] == TASK_IS_RUNNING
            for row in csv.reader(answer.stdout.splitlines())
            if len(row) > QueriedTaskColumn.LAST_RESULT
        )

    def write_definition(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        TextFile(self.definition_path).write(f"{self.render()}\n")
        TextFile(self.record_path).write(
            json.dumps(InstalledLogonTask(self.command, release=self.release).to_json())
        )

    def ending_call(self) -> ProgramCall:
        """
        :return: The call that ends every running instance of the task together with
            every process it started, which ``schtasks /End`` leaves running.
        """
        return ProgramCall(
            PowerShellWord.PROGRAM,
            (
                PowerShellWord.NO_PROFILE,
                PowerShellWord.NON_INTERACTIVE,
                PowerShellWord.EXECUTION_POLICY,
                PowerShellWord.BYPASS,
                PowerShellWord.FILE,
                str(SiteTemplate.END_LOGON_TASK),
                PowerShellWord.TASK_NAME,
                self.task_name,
            ),
        )

    def starting_steps(self) -> tuple[ProgramCall, ...]:
        named = (ScheduledTaskWord.TASK_NAME, self.task_name)
        return (
            self.ending_call(),
            self.controller_call(
                ScheduledTaskWord.CREATE,
                *named,
                ScheduledTaskWord.DEFINITION,
                str(self.definition_path),
                ScheduledTaskWord.REPLACE_EXISTING,
            ),
            self.controller_call(ScheduledTaskWord.RUN, *named),
        )
