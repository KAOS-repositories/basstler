"""
The hints of the features a release declares, shown among Claude Code's spinner tips:
written to a tips file every session start, which the user's settings name once.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.setup.feature_tips
    "${BASSTLER_PYTHON}" -m basstler.setup.feature_tips status
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from cyclopts import App
from pydantic import Field

from basstler.exit_codes import StackExitCode
from basstler.github.release_version import ReleaseVersion
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ClaudeCodeStateLocation, ClaudeCodeVariable
from basstler.package_map import Distribution
from basstler.playbook.feature_hint import FeatureHint
from basstler.playbook.playbook import PlaybookFile
from basstler.setup.locations import SetupUserDataLocation
from basstler.setup.report import CheckResult, CheckStatus
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

LONGEST_TIP_IDENTIFIER = 64
"""
The most characters Claude Code accepts in a tip's identifier.
"""

LONGEST_TIP_TEXT = 500
"""
The most characters Claude Code accepts in a tip's line.
"""

MOST_COOLDOWN_SESSIONS = 1000
"""
The most sessions Claude Code lets a tip wait before it is shown again.
"""

HIGHEST_TIP_PRIORITY = 10
"""
The priority Claude Code prefers a tip by most.
"""

HOME_DIRECTORY_SHORTHAND = "~"
"""
The first part of a settings path that stands for the user's home directory.
"""

# %% the tips file


class SpinnerTip(ValidatedJSONModel):
    """
    One tip in Claude Code's spinner rotation.
    """

    identifier: Annotated[str, Field(alias="id", max_length=LONGEST_TIP_IDENTIFIER)]
    """
    The key Claude Code remembers the tip's showings by.
    """

    text: Annotated[str, Field(max_length=LONGEST_TIP_TEXT)]
    """
    The line shown.
    """

    cooldown_sessions: Annotated[int, Field(alias="cooldownSessions")] = (
        MOST_COOLDOWN_SESSIONS
    )
    """
    How many sessions pass before Claude Code shows the tip again.
    """

    priority: int = HIGHEST_TIP_PRIORITY
    """
    How strongly Claude Code prefers the tip, from -10 to :data:`HIGHEST_TIP_PRIORITY`.
    """


class SpinnerTipsFile(ValidatedJSONModel):
    """
    A file of tips Claude Code adds to its spinner's rotation.
    """

    tips: tuple[SpinnerTip, ...]
    """
    The tips, in the order written.
    """


@dataclass(frozen=True)
class FeatureTips:
    """
    The spinner tips announcing the features a release declares hints for.
    """

    hints: tuple[FeatureHint, ...]
    """
    Every hint the running release declares.
    """

    release: ReleaseVersion | None
    """
    The release the session runs, ``None`` when it runs none.
    """

    def tips_file(self) -> SpinnerTipsFile:
        """
        :return: One tip per hint, keyed by its feature, naming the release.
        """
        name = (
            Distribution.META_PACKAGE
            if self.release is None
            else f"{Distribution.META_PACKAGE} {self.release}"
        )
        return SpinnerTipsFile(
            tuple(
                SpinnerTip(hint.feature, f"New in {name}: {hint.usage}")
                for hint in self.hints
            )
        )


# %% the user's settings


class TipsOverride(ValidatedJSONModel):
    """
    The tips a settings file adds to Claude Code's spinner rotation.
    """

    tips_file: Annotated[str | None, Field(alias="tipsFile")] = None
    """
    The file of extra tips, as written: absolute or starting ``~/``.
    """


class SpinnerTipsSettings(ValidatedJSONModel):
    """
    The spinner tip settings of one Claude Code settings file.
    """

    tips_override: Annotated[
        TipsOverride | None, Field(alias="spinnerTipsOverride")
    ] = None
    """
    The tips the file adds, ``None`` when it adds none.
    """

    @property
    def named_tips_file(self) -> Path | None:
        """
        The file of extra tips the settings name, ``None`` when they name none.
        """
        if self.tips_override is None or self.tips_override.tips_file is None:
            return None
        named = Path(self.tips_override.tips_file)
        if named.parts[:1] != (HOME_DIRECTORY_SHORTHAND,):
            return named
        return Path.home().joinpath(*named.parts[1:])


@dataclass(frozen=True)
class FeatureTipsSetup:
    """
    Whether the user's Claude Code settings name the feature tips file.
    """

    user_settings: Path
    """
    The user's own Claude Code settings file.
    """

    tips_file: Path
    """
    The file the feature tips are written to.
    """

    in_cloud_session: bool = False
    """
    Whether the session runs in the cloud, whose user settings start fresh every
    session.
    """

    def status(self) -> CheckResult:
        """
        :return: Whether Claude Code shows the feature tips, informational unless it
            does, and what to add when not.
        """
        if self.in_cloud_session:
            return CheckResult(
                CheckStatus.INFORMATIONAL,
                "a cloud session starts with fresh user settings, so new features' "
                "hints show among Claude Code's tips only on your own computer",
            )
        settings = (
            SpinnerTipsSettings.from_json(
                json.loads(TextFile(self.user_settings).read())
            )
            if self.user_settings.is_file()
            else SpinnerTipsSettings()
        )
        named = settings.named_tips_file
        if named == self.tips_file:
            return CheckResult(
                CheckStatus.OK,
                f"Claude Code shows new features' hints among its tips, from "
                f"{self.tips_file}",
            )
        if named is not None:
            return CheckResult(
                CheckStatus.INFORMATIONAL,
                f"{self.user_settings} names another tips file ({named}), and Claude "
                f"Code reads one, so the hints in {self.tips_file} are not shown",
            )
        wanted = SpinnerTipsSettings(TipsOverride(str(self.tips_file)))
        return CheckResult(
            CheckStatus.INFORMATIONAL,
            f"Claude Code does not show new features' hints - to show them among "
            f"its tips, add {json.dumps(wanted.to_json())} to {self.user_settings}",
        )


# %% the command line

app = App(help=__doc__)
"""
The command: writes the tips file, or prints whether Claude Code reads it.
"""


@app.default
def write_feature_tips() -> StackExitCode:
    """
    Write the tips of every hint the project's playbook declares to the tips file.

    :return: :attr:`StackExitCode.SUCCESS`.
    """
    project_root = Path(
        os.environ.get(ClaudeCodeVariable.PROJECT_DIRECTORY, Path.cwd())
    )
    tips = FeatureTips(
        PlaybookFile(project_root).read().components_of(FeatureHint),
        ReleaseVersion.installed(Distribution.NOTES),
    )
    path = SetupUserDataLocation.FEATURE_TIPS.under_data_directory(os.environ)
    path.parent.mkdir(parents=True, exist_ok=True)
    TextFile(path).write(json.dumps(tips.tips_file().to_json(), indent=2) + "\n")
    return StackExitCode.SUCCESS


@app.command
def status() -> None:
    """
    Print whether Claude Code shows the feature tips, as a status and a detail.
    """
    setup = FeatureTipsSetup(
        ClaudeCodeStateLocation.state_directory()
        / ClaudeCodeStateLocation.USER_SETTINGS,
        SetupUserDataLocation.FEATURE_TIPS.under_data_directory(os.environ),
        ClaudeCodeVariable.REMOTE.is_true(),
    )
    logger.info(setup.status().fields)


if __name__ == "__main__":
    app()
