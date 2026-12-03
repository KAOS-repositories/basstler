"""
Show a user who upgrades, once, the hints of the features their new release gave them.

The features whose hint was shown are remembered on the personal-notes branch, so a
hint is shown once in all of the user's sessions, cloud ones included.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.personal_notes.feature_hints
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from cyclopts import App
from pydantic import Field

from basstler.class_property import classproperty
from basstler.exit_codes import StackExitCode
from basstler.git.commands import GitCommandRunner
from basstler.git.remote import Remote
from basstler.git.remote_branch import RemoteBranch
from basstler.github.release_version import ReleaseVersion
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ClaudeCodeVariable
from basstler.package_map import Distribution
from basstler.personal_notes.branch import PersonalNotesLocation
from basstler.personal_notes.locations import PersonalNotesProjectLocation
from basstler.playbook.feature_hint import FeatureHint
from basstler.playbook.playbook import PlaybookFile

# %% what the notes remember


@dataclass(frozen=True)
class SeenFeatures:
    """
    The features whose hint the user has been shown.
    """

    features: frozenset[str]
    """
    Each feature's :attr:`FeatureHint.feature`.
    """

    @classmethod
    def from_text(cls, text: str) -> SeenFeatures:
        """
        :param text: The recorded file, one feature per line.
        :return: The features it names.
        """
        return cls(frozenset(line for line in text.splitlines() if line))

    def render(self) -> str:
        """
        :return: The file recording the features, one per line in sorted order.
        """
        return "\n".join(sorted(self.features))


# %% showing the hints


@dataclass(frozen=True)
class FeatureHintNotice:
    """
    The declared hints a user has not been shown yet, taken from their notes branch.
    """

    hints: tuple[FeatureHint, ...]
    """
    Every hint the running release declares.
    """

    notes_branch: RemoteBranch[Remote]
    """
    The personal-notes branch remembering the hints shown.
    """

    @classproperty
    def record_path(cls) -> str:
        """
        The record's path from the notes branch's root, ``/``-separated.
        """
        return PersonalNotesProjectLocation.SEEN_FEATURE_HINTS.as_posix()

    def take_unseen(self) -> tuple[FeatureHint, ...]:
        """
        Record every declared hint as seen, dropping features no longer declared.

        :return: The hints not seen before; none without a notes branch, on the user's
            first record, or when the record could not be pushed.
        """
        tip = self.notes_branch.fetch()
        if tip is None:
            return ()
        recorded = self.notes_branch.repository.git.file_at(tip, self.record_path)
        seen = SeenFeatures.from_text(recorded) if recorded is not None else None
        unseen = tuple(
            hint
            for hint in self.hints
            if seen is not None and hint.feature not in seen.features
        )
        if seen is not None and not unseen:
            return ()
        declared = SeenFeatures(frozenset(hint.feature for hint in self.hints))
        written = self.notes_branch.attempt_write(
            {self.record_path: declared.render()}, "Record the feature hints shown"
        )
        return unseen if written.push.succeeded else ()

    @staticmethod
    def message(hints: tuple[FeatureHint, ...], release: ReleaseVersion | None) -> str:
        """
        :param hints: The hints to show.
        :param release: The release the session runs, ``None`` when it runs none.
        :return: One line per hint, naming the release.
        """
        name = (
            Distribution.META_PACKAGE
            if release is None
            else f"{Distribution.META_PACKAGE} {release}"
        )
        return "\n".join(f"New in {name}: {hint.usage}" for hint in hints)


# %% what Claude Code expects


class HookUserNotice(ValidatedJSONModel):
    """
    What a hook prints to show the user a message beside the session.
    """

    system_message: Annotated[str, Field(alias="systemMessage")]
    """
    The message the user sees.
    """


# %% the command line

app = App(help=__doc__)
"""
The command, which takes no arguments.
"""


@app.default
def show_feature_hints() -> StackExitCode:
    """
    Print the hints the user has not been shown yet as a notice for the user, and
    nothing when there are none.

    :return: :attr:`StackExitCode.SUCCESS`, also when nothing is printed.
    """
    project_root = Path(
        os.environ.get(ClaudeCodeVariable.PROJECT_DIRECTORY, Path.cwd())
    )
    location = PersonalNotesLocation.resolve(project_root, os.environ)
    notes_branch = RemoteBranch(
        Remote(GitCommandRunner(project_root), location.remote), location.branch
    )
    hints = PlaybookFile(project_root).read().components_of(FeatureHint)
    unseen = FeatureHintNotice(hints, notes_branch).take_unseen()
    if unseen:
        notice = HookUserNotice(
            FeatureHintNotice.message(
                unseen, ReleaseVersion.installed(Distribution.NOTES)
            )
        )
        sys.stdout.write(json.dumps(notice.to_json()))
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    app()
