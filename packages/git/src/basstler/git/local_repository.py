"""
The repository of a checkout itself, which its local branches belong to.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.git.commands import HasGitCommandRunner
from basstler.git.repository import GitRepository

# %% the repository


@dataclass(frozen=True)
class LocalRepository(HasGitCommandRunner, GitRepository):
    """
    The repository :attr:`git` runs in, as opposed to any remote of it.
    """

    @property
    def url(self) -> str:
        return self.git.working_directory.as_uri()
