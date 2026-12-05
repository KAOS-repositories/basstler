"""
The components the personal-notes branch's owner adds to a project's playbook, which a
clone runs only once it approved their module's exact content.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from types import ModuleType

from basstler.locations import ProjectLocation
from basstler.playbook.commands import PlaybookCommand
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.exceptions import PersonalPlaybookNotFetched, PlaybookNotDeclared
from basstler.playbook.playbook import Playbook, PlaybookFile, PlaybookFileVariable
from basstler.shell_configuration import FetchedBranchReference, git_value
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger.
"""

# %% approval


class PlaybookGitConfigKey(StrEnum):
    """
    The keys of a clone's git config that say which playbook code the clone runs.
    """

    APPROVED_PERSONAL_PLAYBOOK = "basstler.approvedPersonalPlaybook"
    """
    The git blob id of the personal playbook the clone's owner approved.
    """


# %% the personal playbook


@dataclass(frozen=True)
class PersonalPlaybook:
    """
    The personal playbook module on a clone's fetched personal-notes branch.
    """

    project_root: Path
    """
    The clone.
    """

    @property
    def object_name(self) -> str:
        """
        The module's git object name on the fetched branch.
        """
        return FetchedBranchReference.PERSONAL_NOTES.file_at(
            ProjectLocation.PERSONAL_PLAYBOOK
        )

    def fetched_blob_id(self) -> str | None:
        """
        :return: The git blob id of the module on the fetched branch, ``None`` when the
            branch or the module is missing.
        """
        return git_value(
            self.project_root, "rev-parse", "--verify", "--quiet", self.object_name
        )

    def approved_blob_id(self) -> str | None:
        """
        :return: The git blob id the clone approved, ``None`` when it approved none.
        """
        return git_value(
            self.project_root,
            "config",
            "--get",
            PlaybookGitConfigKey.APPROVED_PERSONAL_PLAYBOOK,
        )

    def git_output(self, *arguments: str) -> str:
        """
        :param arguments: A git subcommand and its arguments.
        :return: The command's output as git wrote it.
        :raises subprocess.CalledProcessError: If the command fails.
        """
        return subprocess.run(
            ["git", *arguments],
            cwd=self.project_root,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout

    def source(self, blob_id: str) -> str:
        """
        :param blob_id: The git blob id of a version of the module.
        :return: That version's source, exactly as stored.
        :raises subprocess.CalledProcessError: If the clone holds no such blob.
        """
        return self.git_output("cat-file", "blob", blob_id)

    def approve(self, blob_id: str) -> None:
        """
        Let the clone run the module while it is the version *blob_id* names.

        :param blob_id: The git blob id of the fetched module.
        :raises PersonalPlaybookNotFetched: If the fetched module is another version.
        """
        fetched_blob_id = self.fetched_blob_id()
        if blob_id != fetched_blob_id:
            raise PersonalPlaybookNotFetched(blob_id, fetched_blob_id)
        self.git_output(
            "config", PlaybookGitConfigKey.APPROVED_PERSONAL_PLAYBOOK, blob_id
        )

    def components(self) -> tuple[PlaybookComponent, ...]:
        """
        :return: The components the module declares when the clone approved the fetched
            version, otherwise none; a fetched version other than the approved one is
            reported as a warning.
        :raises PlaybookNotDeclared: If the approved module declares no
            :class:`Playbook` under :attr:`PlaybookFileVariable.PLAYBOOK`.
        """
        approved_blob_id = self.approved_blob_id()
        if approved_blob_id is None:
            return ()
        fetched_blob_id = self.fetched_blob_id()
        if fetched_blob_id is None:
            return ()
        if fetched_blob_id != approved_blob_id:
            logger.warning(
                f"The personal playbook changed since this clone approved it, so it is "
                f"not run; read it with {PlaybookCommand.SHOW_PERSONAL.invocation} and "
                f"approve it with {PlaybookCommand.APPROVE_PERSONAL.invocation}."
            )
            return ()
        module = ModuleType(ProjectLocation.PERSONAL_PLAYBOOK.stem)
        exec(
            compile(self.source(approved_blob_id), self.object_name, "exec"),
            vars(module),
        )
        playbook = vars(module).get(PlaybookFileVariable.PLAYBOOK)
        if not isinstance(playbook, Playbook):
            raise PlaybookNotDeclared(
                Path(self.object_name), PlaybookFileVariable.PLAYBOOK
            )
        return playbook.components


# %% the playbook a checkout runs


@dataclass(frozen=True)
class CheckoutPlaybook:
    """
    The playbook basstler runs with in a checkout: the project's, followed by the
    components of the personal playbook the clone approved.
    """

    project_root: Path
    """
    The checkout's root.
    """

    @cached_property
    def personal_components(self) -> tuple[PlaybookComponent, ...]:
        """
        The components of the personal playbook the clone approved.
        """
        return PersonalPlaybook(self.project_root).components()

    @property
    def runs_default_playbook(self) -> bool:
        """
        Whether the checkout declares neither a project playbook nor approved personal
        components.
        """
        return (
            not PlaybookFile(self.project_root).path.is_file()
            and not self.personal_components
        )

    def read(self) -> Playbook:
        """
        :return: The project's playbook with the personal components after its own, or
            the project's playbook itself when there are none.
        """
        project_playbook = PlaybookFile(self.project_root).read()
        if not self.personal_components:
            return project_playbook
        return project_playbook.with_components(*self.personal_components)
