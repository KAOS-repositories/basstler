"""
Tests for the ``basstler plan-site`` commands' settings.
"""

from __future__ import annotations

import socket
from dataclasses import replace
import subprocess
import sys
import webbrowser
from pathlib import Path

import pytest

from basstler.github.repository import Repository
from basstler.plan_site import local_commands
from basstler.plan_site.desktop_launcher import DesktopLauncher, StartMenuShortcut
from basstler.environment import OperatingSystemVariable, UserDirectoryVariable
from basstler.plan_site.exceptions import LocalSitePortTaken
from basstler.plan_site.local_commands import (
    Desktop,
    LocalSiteCommand,
    ServeOption,
    ServeSettings,
    install_service,
    open_site,
    plan_site_app,
    serve,
    update_service,
)
from basstler.github.release_version import ReleaseVersion
from basstler.plan_site.logon_task import LogonTaskService, ScheduledTaskWord
from basstler.plan_site.user_service import SystemctlWord, SystemdUserService
from basstler.plan_site.local_server import LocalSiteServer
from basstler.plan_site.locations import LocalBuildLocation, UserServiceLocation
from basstler.text_file import TextFile

from basstler_testing.executable_stubs import NEEDS_SCRIPT_AS_EXECUTABLE


def test_the_service_runs_serve_with_the_settings_it_was_installed_with():
    """
    The installed service's command parses back into the settings it was installed with.
    """
    settings = ServeSettings(
        port=9000,
        stale_after_minutes=10,
        registry=Repository("owner", "notes"),
        repository=(Repository("owner", "a"), Repository("owner", "b")),
    )

    command = settings.service_command()

    assert command.words[:3] == (sys.executable, "-m", local_commands.__name__)
    _, bound, _ = plan_site_app.parse_args(list(command.arguments[2:]))
    assert bound.kwargs["settings"] == settings


def test_a_directory_that_is_no_checkout_names_no_registry(tmp_path: Path):
    """
    Outside a git checkout, no registry is read from notes.
    """
    assert ServeSettings().registry_of_checkout(tmp_path) is None


# %% where builds are kept


def test_builds_are_kept_in_the_user_cache_one_directory_per_port(tmp_path: Path):
    """
    Builds outlive the server, so a restart serves the last one at once.
    """
    settings = ServeSettings(port=9000)

    directory = settings.builds_directory(
        {UserDirectoryVariable.CACHE_HOME.variable: str(tmp_path)}
    )

    assert directory == tmp_path / LocalBuildLocation.BUILDS / "port-9000"


def test_without_a_cache_directory_set_builds_go_under_the_home_directory(
    home_directory: Path,
):
    """
    With ``XDG_CACHE_HOME`` unset, the user's cache is ``~/.cache``.
    """
    directory = ServeSettings(port=9000).builds_directory({})

    assert directory.parent == home_directory / ".cache" / LocalBuildLocation.BUILDS


# %% opening the site


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_installing_the_service_also_installs_the_launcher(
    systemctl_log: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    Once installed, the site is opened from the desktop's apps, with no address to keep.
    """
    monkeypatch.setenv(
        UserDirectoryVariable.CONFIGURATION_HOME.variable, str(tmp_path / "config")
    )
    monkeypatch.setenv(UserDirectoryVariable.DATA_HOME.variable, str(tmp_path / "data"))
    monkeypatch.chdir(tmp_path)
    settings = ServeSettings(port=9000)

    install_service(settings=settings)

    launcher = DesktopLauncher.for_current_user(
        LocalSiteServer.url_on_port(settings.port)
    )
    assert TextFile(launcher.entry_path).read() == f"{launcher.render()}\n"


def test_opening_the_site_opens_its_address_in_the_browser(
    monkeypatch: pytest.MonkeyPatch,
):
    """
    ``open`` names the address, so nobody has to remember it.
    """
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)

    open_site(port=9000)

    assert opened == [LocalSiteServer.url_on_port(9000)]


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_installing_on_a_port_another_server_holds_is_refused(
    systemctl_log: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    A service that could never bind its port is not installed as if it had started.
    """
    monkeypatch.setenv(
        UserDirectoryVariable.CONFIGURATION_HOME.variable, str(tmp_path / "config")
    )
    monkeypatch.setenv("STUB_SYSTEMCTL_EXIT_CODE", "3")
    monkeypatch.chdir(tmp_path)
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()
        port = holder.getsockname()[1]

        with pytest.raises(LocalSitePortTaken):
            install_service(settings=ServeSettings(port=port))

    assert not (tmp_path / "config").exists()


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_reinstalling_while_the_service_itself_holds_the_port_restarts_it(
    systemctl_log: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    The port the running service holds is no reason to refuse installing it anew.
    """
    monkeypatch.setenv(
        UserDirectoryVariable.CONFIGURATION_HOME.variable, str(tmp_path / "config")
    )
    monkeypatch.setenv(UserDirectoryVariable.DATA_HOME.variable, str(tmp_path / "data"))
    monkeypatch.chdir(tmp_path)
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()

        install_service(settings=ServeSettings(port=holder.getsockname()[1]))

    assert TextFile(systemctl_log).read().splitlines()[-1] == (
        f"{SystemctlWord.USER} {SystemctlWord.RESTART} "
        f"{UserServiceLocation.PLAN_SITE_UNIT.name}"
    )


# %% following the plugin's release


@pytest.fixture
def session_release(monkeypatch: pytest.MonkeyPatch) -> ReleaseVersion:
    """
    :return: The release the running package reports itself as.
    """
    release = ReleaseVersion(4, 8, 0)
    monkeypatch.setattr(
        ReleaseVersion, "installed", classmethod(lambda cls, distribution: release)
    )
    return release


@pytest.fixture
def user_configuration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    :return: The user's configuration directory, where the unit is installed.
    """
    configuration = tmp_path / "config"
    monkeypatch.setenv(
        UserDirectoryVariable.CONFIGURATION_HOME.variable, str(configuration)
    )
    return configuration


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_service_of_an_older_release_moves_to_this_one_keeping_its_settings(
    systemctl_log: Path, user_configuration: Path, session_release: ReleaseVersion
):
    """
    The service is installed anew with this interpreter and release, serving as before
    with the ``PATH`` it had.
    """
    settings = ServeSettings(port=9000, registry=Repository.parse("owner/registry"))
    older = SystemdUserService(
        replace(settings.service_command(), program="/gone/python"),
        user_configuration / UserServiceLocation.UNIT_DIRECTORY,
        "/the users/bin",
        release=ReleaseVersion(4, 7, 0),
    )
    older.install()

    update_service()

    assert SystemdUserService.installed_for_current_user() == SystemdUserService(
        settings.service_command(),
        older.unit_directory,
        older.search_path,
        release=session_release,
    )


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_service_of_this_release_is_left_running(
    systemctl_log: Path, user_configuration: Path, session_release: ReleaseVersion
):
    """
    A service already on this release is not restarted.
    """
    SystemdUserService.for_current_user(
        ServeSettings(port=9000).service_command(), session_release
    ).install()
    calls = TextFile(systemctl_log).read()

    update_service()

    assert TextFile(systemctl_log).read() == calls


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_without_an_installed_service_none_is_installed(
    systemctl_log: Path, user_configuration: Path, session_release: ReleaseVersion
):
    """
    Following the release never installs a service nobody asked for.
    """
    update_service()

    assert SystemdUserService.installed_for_current_user() is None


# %% on Windows


@pytest.fixture
def windows_desktop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Desktop:
    """
    :return: The Windows desktop, as the one of this computer, with an account logged
        on and its directories under *tmp_path*.
    """
    monkeypatch.setattr(
        Desktop, "of_this_computer", classmethod(lambda cls: cls.WINDOWS)
    )
    monkeypatch.setenv(OperatingSystemVariable.WINDOWS_USER_DOMAIN, "WORKSTATION")
    monkeypatch.setenv(OperatingSystemVariable.WINDOWS_USER_NAME, "ada")
    monkeypatch.setenv(
        UserDirectoryVariable.CONFIGURATION_HOME.variable, str(tmp_path / "config")
    )
    monkeypatch.setenv(
        UserDirectoryVariable.ROAMING_APPLICATION_DATA.variable,
        str(tmp_path / "application-data"),
    )
    monkeypatch.chdir(tmp_path)
    return Desktop.WINDOWS


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_installing_on_windows_starts_a_logon_task_and_adds_a_start_menu_shortcut(
    schtasks_log: Path, windows_desktop: Desktop
):
    """
    On Windows the service is a Task Scheduler task serving with the settings given, and
    the launcher a shortcut in the Start Menu.
    """
    settings = ServeSettings(port=free_port())

    install_service(settings=settings)

    installed = LogonTaskService.installed_for_current_user()
    assert installed.command == settings.service_command()
    assert TextFile(schtasks_log).read().splitlines()[-1] == (
        f"{ScheduledTaskWord.RUN} {ScheduledTaskWord.TASK_NAME} {installed.task_name}"
    )
    shortcut = StartMenuShortcut.for_current_user(
        LocalSiteServer.url_on_port(settings.port)
    )
    assert TextFile(shortcut.entry_path).read() == f"{shortcut.render()}\n"


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_logon_task_of_an_older_release_moves_to_this_one_keeping_its_settings(
    schtasks_log: Path, windows_desktop: Desktop, session_release: ReleaseVersion
):
    """
    On Windows too, the service is installed anew with this interpreter and release,
    serving as before.
    """
    settings = ServeSettings(port=9000, registry=Repository.parse("owner/registry"))
    older = LogonTaskService.for_current_user(
        replace(settings.service_command(), program="C:\\gone\\python.exe"),
        ReleaseVersion(4, 7, 0),
    )
    older.install()

    update_service()

    assert LogonTaskService.installed_for_current_user() == LogonTaskService(
        settings.service_command(),
        older.directory,
        older.account,
        release=session_release,
    )


def test_a_port_held_while_the_service_does_not_run_stops_the_move_and_says_so(
    windows_desktop: Desktop,
    session_release: ReleaseVersion,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    """
    A server the service does not run, such as one an earlier task left behind, holds
    the port: the move is refused, so it is tried again once the port is free.
    """
    with socket.socket() as holder:
        holder.bind((LocalSiteServer.loopback_address, 0))
        holder.listen()
        older = LogonTaskService.for_current_user(
            ServeSettings(port=holder.getsockname()[1]).service_command(),
            ReleaseVersion(4, 7, 0),
        )
        older.write_definition()
        monkeypatch.setenv("PATH", str(tmp_path))

        with pytest.raises(LocalSitePortTaken):
            update_service()

    assert LogonTaskService.installed_for_current_user() == older


# %% the module run as a program


def free_port() -> int:
    """
    :return: A port of the loopback address no server listens on.
    """
    with socket.socket() as probe:
        probe.bind((LocalSiteServer.loopback_address, 0))
        return probe.getsockname()[1]


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_installing_by_running_the_module_installs_a_service_running_the_module(
    systemctl_log: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    Run as ``python -m``, as basstler tells the user to, the installed service names the
    module itself, not ``__main__``.
    """
    configuration = tmp_path / "config"
    monkeypatch.setenv(
        UserDirectoryVariable.CONFIGURATION_HOME.variable, str(configuration)
    )
    monkeypatch.setenv(UserDirectoryVariable.DATA_HOME.variable, str(tmp_path / "data"))
    port = free_port()

    subprocess.run(
        [
            sys.executable,
            "-m",
            local_commands.__name__,
            LocalSiteCommand.INSTALL_SERVICE,
            ServeOption.PORT,
            str(port),
        ],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        encoding="utf-8",
    )

    installed = SystemdUserService.installed_for_current_user()
    assert installed.command == ServeSettings(port=port).service_command()


# %% ports another server holds


def test_serving_on_a_port_another_server_holds_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    ``serve`` says the port is taken, and how to find what holds it.
    """
    monkeypatch.setenv(
        UserDirectoryVariable.CACHE_HOME.variable, str(tmp_path / "cache")
    )
    monkeypatch.chdir(tmp_path)
    with socket.socket() as holder:
        holder.bind((LocalSiteServer.loopback_address, 0))
        holder.listen()

        with pytest.raises(LocalSitePortTaken):
            serve(settings=ServeSettings(port=holder.getsockname()[1]))


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_moving_the_running_service_to_a_port_another_server_holds_is_refused(
    systemctl_log: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    The running service holds only the port it was installed on, so another taken port
    is still refused.
    """
    monkeypatch.setenv(
        UserDirectoryVariable.CONFIGURATION_HOME.variable, str(tmp_path / "config")
    )
    monkeypatch.setenv(UserDirectoryVariable.DATA_HOME.variable, str(tmp_path / "data"))
    monkeypatch.chdir(tmp_path)
    install_service(settings=ServeSettings(port=free_port()))
    with socket.socket() as holder:
        holder.bind((LocalSiteServer.loopback_address, 0))
        holder.listen()

        with pytest.raises(LocalSitePortTaken):
            install_service(settings=ServeSettings(port=holder.getsockname()[1]))
