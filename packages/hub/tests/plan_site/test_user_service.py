"""
Tests for installing the local plan site as a systemd user unit.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.plan_site.exceptions import UserServiceInstallError
from basstler.plan_site.user_service import SystemdUserService

from basstler_testing.executable_stubs import NEEDS_SCRIPT_AS_EXECUTABLE
from basstler.text_file import TextFile

# %% the unit


@pytest.fixture
def service(tmp_path: Path) -> SystemdUserService:
    """
    A service whose command needs quoting, writing its unit under *tmp_path*.
    """
    return SystemdUserService(
        command=("/an env/python", "-m", "module", "100%", "$HOME"),
        unit_directory=tmp_path / "units",
        search_path="/usr/bin",
    )


def test_the_unit_runs_the_command_with_every_word_quoted(service: SystemdUserService):
    """
    Each word of the command is quoted, and systemd's ``%`` and ``$`` are escaped.
    """
    unit = service.render()

    assert 'ExecStart="/an env/python" "-m" "module" "100%%" "$$HOME"' in unit
    assert 'Environment="PATH=/usr/bin"' in unit


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_installing_writes_the_unit_then_enables_and_restarts_it(
    service: SystemdUserService, systemctl_log: Path
):
    """
    Installing writes the unit, then reloads systemd and enables and restarts it.
    """
    service.install()

    assert TextFile(service.unit_path).read().strip() == service.render()
    assert TextFile(systemctl_log).read().splitlines() == [
        "--user daemon-reload",
        f"--user enable {service.unit_name}",
        f"--user restart {service.unit_name}",
    ]


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_refusing_systemctl_stops_the_installation(
    service: SystemdUserService,
    systemctl_log: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    A ``systemctl`` that fails stops the installation with its error.
    """
    monkeypatch.setenv("STUB_SYSTEMCTL_EXIT_CODE", "1")

    with pytest.raises(UserServiceInstallError):
        service.install()


def test_a_computer_without_systemd_is_told_so(
    service: SystemdUserService, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """
    Without ``systemctl`` on the path, the installation says systemd is missing.
    """
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(UserServiceInstallError):
        service.install()

    assert not service.unit_path.exists()


# %% reading the installed unit


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_the_installed_command_reads_back_as_it_was_given(
    service: SystemdUserService, systemctl_log: Path
):
    """
    The command an installed unit runs reads back word for word, quoting undone.
    """
    service.install()

    assert service.installed_command() == service.command


def test_with_no_unit_installed_there_is_no_installed_command(
    service: SystemdUserService,
):
    """
    Before the unit is installed, it runs no command.
    """
    assert service.installed_command() is None
