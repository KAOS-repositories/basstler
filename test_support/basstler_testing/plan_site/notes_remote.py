"""
A directory standing in for GitHub, holding repositories whose notes branch carries
given plans files.
"""

from __future__ import annotations

from pathlib import Path

from basstler.git.commands import GitCommandRunner
from basstler.github.repository import Repository
from basstler.locations import ProjectLocation
from basstler.shell_configuration import PersonalNotesSetting
from basstler.text_file import TextFile

# %% publishing a notes branch


def publish_notes(remote_root: Path, repository: Repository, files: dict[Path, str]):
    """
    Create a bare repository standing in for one on GitHub, whose notes branch holds
    ``files``.

    :param remote_root: The directory standing in for GitHub, as
        :meth:`Repository.clone_url_under` takes it.
    :param repository: The repository to create under it.
    :param files: File contents, keyed by their path inside the plans directory.
    """
    remote = Path(repository.clone_url_under(str(remote_root)))
    work = remote.with_suffix(".work")
    for directory in (remote, work):
        directory.mkdir(parents=True)
        GitCommandRunner(directory).run("init", "--quiet")
    GitCommandRunner(remote).run("config", "core.bare", "true")
    for relative_path, content in files.items():
        path = work / ProjectLocation.PLANS / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        TextFile(path).write(content)
    git = GitCommandRunner(work)
    git.run("add", "--all")
    git.run(
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t",
        "commit",
        "--quiet",
        "--allow-empty",
        "-m",
        "n",
    )
    git.run(
        "push", "--quiet", str(remote), f"HEAD:{PersonalNotesSetting.BRANCH.default}"
    )
