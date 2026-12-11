"""
Tests for the launcher that opens the locally served plan site from the desktop.
"""

from __future__ import annotations

from pathlib import Path

from basstler.plan_site.desktop_launcher import DesktopLauncher, StartMenuShortcut
from basstler.environment import UserDirectoryVariable
from basstler.plan_site.locations import LauncherLocation
from basstler.text_file import TextFile

SITE_URL = "http://127.0.0.1:8765/"
"""
The address a launcher in these tests opens.
"""

# %% the entry


def test_the_launcher_is_listed_under_its_name_and_opens_the_site():
    """
    The desktop lists it as :attr:`DesktopLauncher.listed_name`, and starting it opens
    the address in the user's browser.
    """
    entry = DesktopLauncher(SITE_URL, Path("applications")).render()

    assert f"Name={DesktopLauncher.listed_name}" in entry.splitlines()
    assert f"Exec=xdg-open {SITE_URL}" in entry.splitlines()


def test_installing_writes_the_entry_where_the_desktop_reads_applications(
    tmp_path: Path,
):
    """
    The entry is written to the user's own applications directory, under
    ``XDG_DATA_HOME``.
    """
    launcher = DesktopLauncher.for_current_user(
        SITE_URL, {UserDirectoryVariable.DATA_HOME.variable: str(tmp_path)}
    )

    launcher.install()

    assert TextFile(
        tmp_path / LauncherLocation.APPLICATIONS / LauncherLocation.PLAN_SITE_ENTRY
    ).read() == (f"{launcher.render()}\n")


def test_without_a_data_directory_set_the_entry_goes_under_the_home_directory(
    home_directory: Path,
):
    """
    With ``XDG_DATA_HOME`` unset, the desktop reads applications from
    ``~/.local/share``.
    """
    launcher = DesktopLauncher.for_current_user(SITE_URL, {})

    assert launcher.application_directory == (
        home_directory / ".local" / "share" / LauncherLocation.APPLICATIONS
    )


# %% the Start Menu shortcut


def test_the_shortcut_opens_the_site():
    """
    Windows opens the shortcut's address in the user's browser.
    """
    shortcut = StartMenuShortcut(SITE_URL, Path("programs")).render()

    assert shortcut.splitlines() == ["[InternetShortcut]", f"URL={SITE_URL}"]


def test_installing_writes_the_shortcut_where_the_start_menu_lists_it_by_name(
    tmp_path: Path,
):
    """
    The shortcut is written to the user's own Start Menu programs, under ``APPDATA``, in
    a file named as the Start Menu lists it.
    """
    shortcut = StartMenuShortcut.for_current_user(
        SITE_URL,
        {UserDirectoryVariable.ROAMING_APPLICATION_DATA.variable: str(tmp_path)},
    )

    shortcut.install()

    assert TextFile(
        tmp_path
        / LauncherLocation.START_MENU_PROGRAMS
        / f"{StartMenuShortcut.listed_name}.url"
    ).read() == (f"{shortcut.render()}\n")
