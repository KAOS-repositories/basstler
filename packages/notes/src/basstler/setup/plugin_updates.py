"""
Whether the running basstler plugin updates itself, and whether a newer release is out.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from cyclopts import App
from pydantic import Field, TypeAdapter

from basstler.github.release_version import ReleaseVersion
from basstler.json_model import ValidatedJSONModel
from basstler.locations import (
    ClaudeCodeStateLocation,
    ClaudeCodeVariable,
    ProjectLocation,
)
from basstler.package_map import Distribution
from basstler.setup.report import CheckResult, CheckStatus
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

# %% what Claude Code records


class MarketplaceEntry(ValidatedJSONModel):
    """
    One marketplace, as Claude Code records it or a settings file declares it.
    """

    auto_update: Annotated[bool, Field(alias="autoUpdate")] = False
    """
    Whether Claude Code updates the marketplace's plugins when a session starts.
    """


class MarketplaceSettings(ValidatedJSONModel):
    """
    The marketplaces one settings file declares.
    """

    marketplaces: Annotated[
        dict[str, MarketplaceEntry], Field(alias="extraKnownMarketplaces")
    ] = field(default_factory=dict)
    """
    Each marketplace, by the name plugins are installed from it under.
    """


# %% the running plugin


@dataclass(frozen=True)
class PluginInstallation:
    """
    Where the running plugin was installed from, and whether Claude Code updates it.
    """

    plugin_root: Path
    """
    The running plugin's directory.
    """

    state_directory: Path
    """
    Where Claude Code keeps its state.
    """

    project_root: Path
    """
    The project the session runs in, whose settings may declare marketplaces too.
    """

    in_cloud_session: bool = False
    """
    Whether the session runs in the cloud, whose plugins the claude.ai account or its
    organization installs, beyond the reach of ``/plugin``'s settings.
    """

    @property
    def marketplace(self) -> str | None:
        """
        The marketplace the plugin was installed from, ``None`` when it was not.
        """
        cache = self.state_directory / ClaudeCodeStateLocation.PLUGIN_CACHE
        if not self.plugin_root.resolve().is_relative_to(cache.resolve()):
            return None
        return self.plugin_root.resolve().relative_to(cache.resolve()).parts[0]

    @property
    def is_account_copy(self) -> bool:
        """
        Whether the plugin is the copy synced from the user's claude.ai account.
        """
        synced = self.state_directory / ClaudeCodeStateLocation.SYNCED_PLUGINS
        return self.plugin_root.resolve().is_relative_to(synced.resolve())

    def updates_itself(self, marketplace: str) -> bool:
        """
        :param marketplace: The marketplace the plugin was installed from.
        :return: Whether Claude Code's record or any settings file turns its updates on.
        """
        recorded = self.state_directory / ClaudeCodeStateLocation.KNOWN_MARKETPLACES
        known = (
            TypeAdapter(dict[str, MarketplaceEntry]).validate_python(
                json.loads(TextFile(recorded).read())
            )
            if recorded.is_file()
            else {}
        )
        settings_files = (
            self.state_directory / ClaudeCodeStateLocation.USER_SETTINGS,
            self.project_root / ProjectLocation.PROJECT_SETTINGS,
            self.project_root / ProjectLocation.LOCAL_PROJECT_SETTINGS,
        )
        declared = [
            MarketplaceSettings.from_json(json.loads(TextFile(path).read()))
            for path in settings_files
            if path.is_file()
        ]
        entries = [
            known.get(marketplace),
            *(settings.marketplaces.get(marketplace) for settings in declared),
        ]
        return any(entry.auto_update for entry in entries if entry is not None)

    def update_status(
        self, running: ReleaseVersion | None, latest: ReleaseVersion | None
    ) -> CheckResult:
        """
        :param running: The release this session runs, ``None`` for no release.
        :param latest: basstler's latest release, ``None`` when it could not be read.
        :return: Whether the plugin updates itself, and how to make it.
        """
        newer = (
            f"; basstler {latest} is out, this session runs {running}"
            if running is not None and latest is not None and running < latest
            else ""
        )
        if self.in_cloud_session:
            return CheckResult(
                CheckStatus.INFORMATIONAL,
                "a cloud session runs the plugin the claude.ai account or its "
                f"organization installed, which updates with that marketplace{newer}",
            )
        marketplace = self.marketplace
        if marketplace is not None and self.updates_itself(marketplace):
            return CheckResult(
                CheckStatus.OK,
                f"Claude Code updates it from the marketplace '{marketplace}' when a "
                f"session starts{newer}",
            )
        if marketplace is not None:
            return CheckResult(
                CheckStatus.NEEDS_SETUP,
                f"it does not update itself{newer} - in /plugin, open Marketplaces, "
                f"choose '{marketplace}' and select Enable auto-update",
            )
        if self.is_account_copy:
            return CheckResult(
                CheckStatus.INFORMATIONAL,
                "this session runs the copy synced from your claude.ai account, which "
                f"changes only when that account's marketplace is updated{newer}",
            )
        return CheckResult(
            CheckStatus.INFORMATIONAL,
            f"it runs from {self.plugin_root}, not from a marketplace, so nothing "
            f"updates it{newer}",
        )


# %% the command

plugin_updates_app = App(
    name="plugin-updates",
    help="Say whether the basstler plugin updates itself.",
)
"""
The command printing the update status as a ``check-setup.sh`` row's status and detail.
"""


@plugin_updates_app.default
def print_update_status(*, plugin_root: Path, latest_release: str = "") -> None:
    """
    Print whether the running plugin updates itself, as a status and a detail.

    :param plugin_root: The running plugin's directory.
    :param latest_release: basstler's latest release tag, empty when not read.
    """
    installation = PluginInstallation(
        plugin_root,
        ClaudeCodeStateLocation.state_directory(),
        Path(os.environ.get(ClaudeCodeVariable.PROJECT_DIRECTORY, Path.cwd())),
        ClaudeCodeVariable.REMOTE.is_true(),
    )
    status = installation.update_status(
        ReleaseVersion.installed(Distribution.NOTES),
        ReleaseVersion.from_tag(latest_release),
    )
    logger.info(status.fields)


if __name__ == "__main__":
    plugin_updates_app()
