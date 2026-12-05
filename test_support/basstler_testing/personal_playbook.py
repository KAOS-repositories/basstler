"""
A clone whose fetched personal-notes branch holds a personal playbook module.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from basstler.locations import ProjectLocation
from basstler.shell_configuration import FetchedBranchReference
from basstler.text_file import TextFile

REGULAR_FILE_MODE = "100644"
"""
The mode git records a file that is neither executable nor a link with.
"""

# %% the clone


@dataclass(frozen=True)
class PersonalPlaybookClone:
    """
    A git clone whose fetched personal-notes branch a test gives a personal playbook.
    """

    root: Path
    """
    The clone's working tree.
    """

    @classmethod
    def create(cls, root: Path) -> PersonalPlaybookClone:
        """
        :param root: Where to create the clone, which need not exist yet.
        :return: A clone with no fetched personal-notes branch.
        """
        root.mkdir(parents=True, exist_ok=True)
        clone = cls(root)
        clone.git("init", "--quiet")
        return clone

    def git(self, *arguments: str, index: Path | None = None) -> str:
        """
        :param arguments: A git subcommand and its arguments.
        :param index: The index file to use instead of the clone's own.
        :return: The command's trimmed output.
        """
        environment = dict(os.environ)
        if index is not None:
            environment["GIT_INDEX_FILE"] = str(index)
        return subprocess.run(
            ["git", *arguments],
            cwd=self.root,
            env=environment,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.strip()

    def publish(self, module: Path) -> str:
        """
        Make the fetched personal-notes branch hold *module*'s text at
        :attr:`ProjectLocation.PERSONAL_PLAYBOOK`, as a fetch of a new commit would.

        :param module: The playbook module to publish.
        :return: The git blob id of the published module.
        """
        blob_id = self.git("hash-object", "-w", str(module))
        index = self.root / ".git" / "personal-notes-index"
        index.unlink(missing_ok=True)
        self.git(
            "update-index",
            "--add",
            "--cacheinfo",
            f"{REGULAR_FILE_MODE},{blob_id},"
            f"{PurePosixPath(ProjectLocation.PERSONAL_PLAYBOOK)}",
            index=index,
        )
        tree_id = self.git("write-tree", index=index)
        commit_id = self.git(
            "-c",
            "user.name=Notes Owner",
            "-c",
            "user.email=owner@example.com",
            "commit-tree",
            tree_id,
            "-m",
            "Publish the personal playbook",
        )
        self.git("update-ref", FetchedBranchReference.PERSONAL_NOTES, commit_id)
        return blob_id

    def declare_project_playbook(self, module: Path) -> None:
        """
        :param module: A playbook module to copy to the clone's root as the project's own.
        """
        TextFile(self.root / ProjectLocation.PLAYBOOK).write(TextFile(module).read())
