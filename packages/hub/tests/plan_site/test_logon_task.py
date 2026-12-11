"""
Tests for installing the local plan site as a Task Scheduler task on Windows.
"""

from __future__ import annotations

import subprocess
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree

import pytest

from basstler.environment import OperatingSystemVariable, UserDirectoryVariable
from basstler.github.release_version import ReleaseVersion
from basstler.plan_site.exceptions import UserServiceInstallError
from basstler.plan_site.logon_task import (
    ConsoleHostWord,
    LogonTaskService,
    ScheduledTaskWord,
    WindowsAccount,
)
from basstler.program_call import ProgramCall
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.executable_stubs import NEEDS_SCRIPT_AS_EXECUTABLE

TASK_SCHEMA = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"
"""
The namespace every element of a task's definition is in.
"""

# %% the account


def test_the_logged_on_account_is_named_with_its_domain_first():
    """
    The account the environment names is written as Windows names it.
    """
    account = WindowsAccount.from_environment(
        {
            OperatingSystemVariable.WINDOWS_USER_DOMAIN: "WORKSTATION",
            OperatingSystemVariable.WINDOWS_USER_NAME: "ada",
        }
    )

    assert account == WindowsAccount("ada", "WORKSTATION")
    assert str(account) == "WORKSTATION\\ada"


# %% the task


@pytest.fixture
def service(tmp_path: Path) -> LogonTaskService:
    """
    A task whose command needs quoting, keeping its files under *tmp_path*.
    """
    return LogonTaskService(
        command=ProgramCall("C:\\an env\\python.exe", ("-m", "module", "a&b", "<tag>")),
        directory=tmp_path / "task",
        account=WindowsAccount("ada", "WORKSTATION"),
        release=ReleaseVersion(4, 8, 0),
    )


def test_the_task_runs_the_command_in_a_console_without_a_window(
    service: LogonTaskService,
):
    """
    The task starts the headless console host, which runs the command's words quoted as
    Windows splits them.
    """
    action = ElementTree.fromstring(service.render().encode()).find(
        f"{TASK_SCHEMA}Actions/{TASK_SCHEMA}Exec"
    )

    assert action.findtext(f"{TASK_SCHEMA}Command") == ConsoleHostWord.PROGRAM
    assert action.findtext(f"{TASK_SCHEMA}Arguments") == subprocess.list2cmdline(
        [ConsoleHostWord.HEADLESS, *service.command.words]
    )


def test_the_task_starts_when_its_own_account_logs_on(service: LogonTaskService):
    """
    The logon that starts the task, and the account it runs as, are the user's own.
    """
    definition = ElementTree.fromstring(service.render().encode())

    assert [
        definition.findtext(f"{TASK_SCHEMA}{owner}/{TASK_SCHEMA}UserId")
        for owner in (
            f"Triggers/{TASK_SCHEMA}LogonTrigger",
            f"Principals/{TASK_SCHEMA}Principal",
        )
    ] == [str(service.account), str(service.account)]


def test_an_account_named_beyond_ascii_is_written_in_ascii_and_reads_back(
    service: LogonTaskService,
):
    """
    The definition holds no character whose bytes depend on the file's encoding, and
    still names the account as it is spelled.
    """
    named = replace(service, account=WindowsAccount("Zo\u00eb", "WORKSTATION"))

    definition = named.render()

    assert definition.isascii()
    assert ElementTree.fromstring(definition).findtext(
        f"{TASK_SCHEMA}Principals/{TASK_SCHEMA}Principal/{TASK_SCHEMA}UserId"
    ) == str(named.account)


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_installing_registers_the_definition_then_starts_the_task_anew(
    service: LogonTaskService, schtasks_log: Path
):
    """
    Installing writes the definition, registers it over an earlier one, ends the running
    task and runs it.
    """
    service.install()

    named = f"{ScheduledTaskWord.TASK_NAME} {service.task_name}"
    assert TextFile(service.definition_path).read().strip() == service.render()
    assert TextFile(schtasks_log).read().splitlines() == [
        f"{ScheduledTaskWord.CREATE} {named} {ScheduledTaskWord.DEFINITION} "
        f"{service.definition_path} {ScheduledTaskWord.REPLACE_EXISTING}",
        f"{ScheduledTaskWord.END} {named}",
        f"{ScheduledTaskWord.RUN} {named}",
    ]


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_refusing_task_scheduler_stops_the_installation(
    service: LogonTaskService, schtasks_log: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    A ``schtasks`` that fails stops the installation with its error.
    """
    monkeypatch.setenv("STUB_SCHTASKS_EXIT_CODE", "1")

    with pytest.raises(UserServiceInstallError):
        service.install()


def test_a_computer_without_the_task_scheduler_is_told_so(
    service: LogonTaskService, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """
    Without ``schtasks`` on the path, nothing is written and the installation says so.
    """
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(UserServiceInstallError):
        service.install()

    assert not service.directory.exists()


# %% reading the installed task


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_the_installed_task_reads_back_as_the_service_that_installed_it(
    schtasks_log: Path, tmp_path: Path
):
    """
    The installed task reads back with its command, word for word, and its release.
    """
    environment = {
        UserDirectoryVariable.CONFIGURATION_HOME.variable: str(tmp_path / "config"),
        OperatingSystemVariable.WINDOWS_USER_DOMAIN: "WORKSTATION",
        OperatingSystemVariable.WINDOWS_USER_NAME: "ada",
    }
    service = LogonTaskService.for_current_user(
        ProgramCall("C:\\an env\\python.exe", ("-m", "module", "a&b", "<tag>")),
        ReleaseVersion(4, 8, 0),
        environment,
    )
    service.install()

    assert LogonTaskService.installed_for_current_user(environment) == service
    assert service.installed_command() == service.command


def test_with_no_task_installed_no_service_reads_back(
    service: LogonTaskService, tmp_path: Path
):
    """
    Before a task is installed, there is no installed service and it runs no command.
    """
    environment = {
        UserDirectoryVariable.CONFIGURATION_HOME.variable: str(tmp_path / "config"),
        OperatingSystemVariable.WINDOWS_USER_DOMAIN: "WORKSTATION",
        OperatingSystemVariable.WINDOWS_USER_NAME: "ada",
    }

    assert LogonTaskService.installed_for_current_user(environment) is None
    assert service.installed_command() is None


# %% whether the task runs


@NEEDS_SCRIPT_AS_EXECUTABLE
@pytest.mark.parametrize(
    ("answer", "exit_code", "active"),
    [
        (DatasetLocation.SCHEDULED_TASK_RUNNING, 0, True),
        (DatasetLocation.SCHEDULED_TASK_READY, 0, False),
        (None, 1, False),
    ],
)
def test_a_task_is_active_while_the_task_scheduler_reports_it_running(
    service: LogonTaskService,
    schtasks_log: Path,
    monkeypatch: pytest.MonkeyPatch,
    answer: Path | None,
    exit_code: int,
    active: bool,
):
    """
    A task whose last result says it still runs is active; one whose last run ended, or
    that the Task Scheduler does not know, is not.
    """
    if answer is not None:
        monkeypatch.setenv("STUB_SCHTASKS_ANSWER", str(answer))
    monkeypatch.setenv("STUB_SCHTASKS_EXIT_CODE", str(exit_code))

    assert service.is_active() == active


def test_without_the_task_scheduler_no_task_is_active(
    service: LogonTaskService, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """
    Without ``schtasks`` on the path, the task does not run.
    """
    monkeypatch.setenv("PATH", str(tmp_path))

    assert not service.is_active()
