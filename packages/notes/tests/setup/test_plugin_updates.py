"""
Tests for telling whether the running basstler plugin updates itself.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from basstler.github.release_version import ReleaseVersion
from basstler.locations import ClaudeCodeStateLocation, ProjectLocation
from basstler.setup.plugin_updates import PluginInstallation
from basstler.setup.report import CheckStatus
from basstler.text_file import TextFile

# %% an installation

MARKETPLACE = "basstler"
"""
The name the user installed the plugin's marketplace under.
"""


def write_json(path: Path, content: dict[str, Any]) -> None:
    """
    Write *content* to *path* as JSON, creating its directory.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    TextFile(path).write(json.dumps(content))


def marketplace_entry(auto_update: bool) -> dict[str, Any]:
    """
    :return: A marketplace entry as Claude Code writes it, updating itself or not.
    """
    return {
        "source": {"source": "github", "repo": "KAOS-repositories/basstler"},
        "autoUpdate": auto_update,
    }


@pytest.fixture
def state_directory(tmp_path: Path) -> Path:
    """
    :return: Claude Code's state directory, recording the marketplace without updates.
    """
    state = tmp_path / "claude"
    write_json(
        state / ClaudeCodeStateLocation.KNOWN_MARKETPLACES,
        {MARKETPLACE: marketplace_entry(False)},
    )
    return state


def installed_from_marketplace(
    state_directory: Path, tmp_path: Path
) -> PluginInstallation:
    """
    :return: The plugin as Claude Code installs it from :data:`MARKETPLACE`.
    """
    return PluginInstallation(
        state_directory
        / ClaudeCodeStateLocation.PLUGIN_CACHE
        / MARKETPLACE
        / "basstler"
        / "4.9.1",
        state_directory,
        tmp_path / "project",
    )


# %% where it was installed from


def test_a_plugin_in_the_cache_was_installed_from_its_marketplace(
    state_directory: Path, tmp_path: Path
):
    assert installed_from_marketplace(state_directory, tmp_path).marketplace == (
        MARKETPLACE
    )


def test_a_plugin_synced_from_the_account_is_the_account_copy(
    state_directory: Path, tmp_path: Path
):
    installation = PluginInstallation(
        state_directory
        / ClaudeCodeStateLocation.SYNCED_PLUGINS
        / "bucket"
        / "basstler",
        state_directory,
        tmp_path,
    )

    assert (installation.marketplace, installation.is_account_copy) == (None, True)


# %% whether it updates itself


@pytest.mark.parametrize(
    "settings_file",
    [
        ClaudeCodeStateLocation.KNOWN_MARKETPLACES,
        ClaudeCodeStateLocation.USER_SETTINGS,
        ProjectLocation.PROJECT_SETTINGS,
        ProjectLocation.LOCAL_PROJECT_SETTINGS,
    ],
)
def test_auto_update_turned_on_anywhere_means_it_updates_itself(
    state_directory: Path, tmp_path: Path, settings_file: Path
):
    """
    Claude Code's own record, the user's settings and the project's settings each turn
    updates on.
    """
    installation = installed_from_marketplace(state_directory, tmp_path)
    if settings_file == ClaudeCodeStateLocation.KNOWN_MARKETPLACES:
        write_json(
            state_directory / settings_file, {MARKETPLACE: marketplace_entry(True)}
        )
    elif settings_file == ClaudeCodeStateLocation.USER_SETTINGS:
        write_json(
            state_directory / settings_file,
            {"extraKnownMarketplaces": {MARKETPLACE: marketplace_entry(True)}},
        )
    else:
        write_json(
            installation.project_root / settings_file,
            {"extraKnownMarketplaces": {MARKETPLACE: marketplace_entry(True)}},
        )

    assert installation.updates_itself(MARKETPLACE) is True


def test_without_auto_update_turned_on_it_does_not_update_itself(
    state_directory: Path, tmp_path: Path
):
    assert (
        installed_from_marketplace(state_directory, tmp_path).updates_itself(
            MARKETPLACE
        )
        is False
    )


# %% what the check says


def test_a_plugin_that_does_not_update_itself_needs_setup_naming_its_marketplace(
    state_directory: Path, tmp_path: Path
):
    """
    The row names the marketplace to turn updates on for in ``/plugin``.
    """
    status = installed_from_marketplace(state_directory, tmp_path).update_status(
        ReleaseVersion(4, 9, 1), ReleaseVersion(4, 9, 1)
    )

    assert status.status == CheckStatus.NEEDS_SETUP
    assert f"choose '{MARKETPLACE}'" in status.detail


def test_a_plugin_that_updates_itself_is_set_up(state_directory: Path, tmp_path: Path):
    write_json(
        state_directory / ClaudeCodeStateLocation.KNOWN_MARKETPLACES,
        {MARKETPLACE: marketplace_entry(True)},
    )

    status = installed_from_marketplace(state_directory, tmp_path).update_status(
        ReleaseVersion(4, 9, 1), ReleaseVersion(4, 9, 1)
    )

    assert status.status == CheckStatus.OK


@pytest.mark.parametrize(
    ("latest", "says_newer"),
    [
        (ReleaseVersion(4, 10, 0), True),
        (ReleaseVersion(4, 9, 1), False),
        (None, False),
    ],
    ids=["newer", "current", "not read"],
)
def test_a_newer_release_is_said_only_when_one_is_out(
    state_directory: Path,
    tmp_path: Path,
    latest: ReleaseVersion | None,
    says_newer: bool,
):
    status = installed_from_marketplace(state_directory, tmp_path).update_status(
        ReleaseVersion(4, 9, 1), latest
    )

    assert (f"basstler {latest} is out" in status.detail) is says_newer


def test_the_account_copy_is_context_not_a_setup_step(
    state_directory: Path, tmp_path: Path
):
    """
    ``/plugin``'s setting does not reach the copy synced from the account.
    """
    installation = PluginInstallation(
        state_directory
        / ClaudeCodeStateLocation.SYNCED_PLUGINS
        / "bucket"
        / "basstler",
        state_directory,
        tmp_path,
    )

    status = installation.update_status(ReleaseVersion(4, 9, 1), None)

    assert status.status == CheckStatus.INFORMATIONAL


def test_a_cloud_session_is_never_asked_to_turn_updates_on(
    state_directory: Path, tmp_path: Path
):
    """
    ``/plugin``'s setting does not reach a cloud session's plugin, even one in the
    marketplace cache with updates off.
    """
    local = installed_from_marketplace(state_directory, tmp_path)
    cloud = PluginInstallation(
        local.plugin_root, local.state_directory, local.project_root, True
    )

    assert cloud.update_status(ReleaseVersion(4, 9, 1), None).status == (
        CheckStatus.INFORMATIONAL
    )
