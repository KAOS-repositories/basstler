"""
Changing the checkout a command was invoked in for a while: detaching it, or adding a
worktree to it.
"""

from __future__ import annotations

import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from basstler.git.branch import Branch
from basstler.git.commands import GitCommandRunner, HasGitCommandRunner
from basstler.git.local_repository import LocalRepository

if TYPE_CHECKING:
    from types import TracebackType

# %% a change undone afterwards


@dataclass(frozen=True)
class CheckoutChange(HasGitCommandRunner, ABC):
    """
    A change to the invoking checkout, :attr:`git`, undone when the context it is
    entered as exits.
    """

    @abstractmethod
    def undoing_command(self) -> tuple[str, ...]:
        """
        :return: The git command undoing the change, empty when nothing is to undo.
        """

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """
        Undo the change.

        While an exception is on its way out the undo is only attempted, so its failure
        never replaces that exception.

        :raises GitCommandFailed: If the undo fails while no exception is.
        """
        command = self.undoing_command()
        if not command:
            return
        if exception is not None:
            self.git.attempt(*command)
            return
        self.git.run(*command)


# %% the invoking checkout, detached


@dataclass(frozen=True)
class DetachedCheckout(CheckoutChange):
    """
    The invoking checkout, detached at the same commit with the same files, so another
    worktree can check its branch out; it is put back on the branch afterwards.
    """

    branch: Branch[LocalRepository] | None
    """
    The branch it was on, ``None`` when it was already detached.
    """

    @classmethod
    def detaching(cls, git: GitCommandRunner) -> DetachedCheckout:
        """
        :param git: The checkout to detach.
        :return: The detachment, to be used as a context manager so it is undone.
        """
        name = git.checked_out_branch()
        if not name:
            return cls(git, None)
        return cls(git, Branch(LocalRepository(git), name))

    def __enter__(self) -> DetachedCheckout:
        """
        :return: This detachment, once the checkout is off its branch.
        """
        if self.branch is not None:
            self.git.run("checkout", "--quiet", "--detach")
        return self

    def undoing_command(self) -> tuple[str, ...]:
        if self.branch is None:
            return ()
        return "checkout", "--quiet", self.branch.name


# %% the worktree branches are switched in


@dataclass(frozen=True)
class ScratchWorktree(CheckoutChange):
    """
    A worktree added to the invoking checkout outside the project, where branches are
    checked out without changing the checkout's files; the branches it moves are the
    repository's own.
    """

    worktree: GitCommandRunner
    """
    The runner switching branches in the worktree.
    """

    @classmethod
    def added_to(cls, git: GitCommandRunner) -> ScratchWorktree:
        """
        :param git: The checkout to add it to.
        :return: The worktree, detached at the checkout's commit, to be used as a context
            manager so it is removed again.
        """
        path = Path(tempfile.mkdtemp(prefix="basstler-worktree-"))
        git.run("worktree", "add", "--quiet", "--detach", str(path), "HEAD")
        return cls(git, GitCommandRunner(working_directory=path))

    def __enter__(self) -> GitCommandRunner:
        """
        :return: The runner to switch branches through.
        """
        return self.worktree

    def undoing_command(self) -> tuple[str, ...]:
        return "worktree", "remove", "--force", str(self.worktree.working_directory)
