"""
Tests for the ``basstler plan-site`` commands' settings.
"""

from __future__ import annotations

import sys
import webbrowser
from pathlib import Path

import pytest

from basstler.github.repository import Repository
from basstler.plan_site import local_commands
from basstler.plan_site.desktop_launcher import DesktopLauncher
from basstler.plan_site.environment import UserDirectoryVariable
from basstler.plan_site.local_commands import (
    ServeSettings,
    install_service,
    open_site,
    plan_site_app,
)
from basstler.plan_site.local_server import local_site_url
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

    assert command[:3] == (sys.executable, "-m", local_commands.__name__)
    _, bound, _ = plan_site_app.parse_args(list(command[3:]))
    assert bound.kwargs["settings"] == settings


def test_a_directory_that_is_no_checkout_names_no_registry(tmp_path: Path):
    """
    Outside a git checkout, no registry is read from notes.
    """
    assert ServeSettings().registry_of_checkout(tmp_path) is None


# %% opening the site


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_installing_the_service_also_installs_the_launcher(
    systemctl_log: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    Once installed, the site is opened from the desktop's apps, with no address to keep.
    """
    monkeypatch.setenv(
        UserDirectoryVariable.CONFIGURATION_HOME, str(tmp_path / "config")
    )
    monkeypatch.setenv(UserDirectoryVariable.DATA_HOME, str(tmp_path / "data"))
    monkeypatch.chdir(tmp_path)
    settings = ServeSettings(port=9000)

    install_service(settings=settings)

    launcher = DesktopLauncher.for_current_user(local_site_url(settings.port))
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

    assert opened == [local_site_url(9000)]
