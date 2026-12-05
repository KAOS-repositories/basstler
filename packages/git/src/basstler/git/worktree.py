"""
Switching branches away from the checkout a command was invoked in.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from basstler.git.commands import GitCommandRunner

if TYPE_CHECKING:
    from types import TracebackType

# %% the invoking checkout


@dataclass(frozen=True)
class DetachedCheckout:
    """
    The invoking checkout, detached at the same commit with the same files, so another
    worktree can check its branch out; it is put back on the branch afterwards.
    """

    git: GitCommandRunner
    """
    The invoking checkout.
    """

    branch: str
    """
    The branch it was on, empty when it was already detached.
    """

    @classmethod
    def of(cls, git: GitCommandRunner) -> DetachedCheckout:
        """:param git: The checkout to detach.
        :return: The detachment, to be used as a context manager so it is undone."""
        return cls(git, git.checked_out_branch())

    def __enter__(self) -> DetachedCheckout:
        """:return: This detachment, once the checkout is off its branch."""
        if self.branch:
            self.git.run("checkout", "--quiet", "--detach")
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """
        Put the checkout back on its branch, attempted so a failure never replaces an
        exception on its way out; the checkout then stays detached where it started.
        """
        if self.branch:
            self.git.attempt("checkout", "--quiet", self.branch)


# %% the worktree branches are switched in


@dataclass(frozen=True)
class ScratchWorktree:
    """
    A worktree outside the project, where branches are checked out without changing the
    invoking checkout's files; the branches it moves are the repository's own.
    """

    git: GitCommandRunner
    """
    The runner every branch switch goes through.
    """

    origin: GitCommandRunner
    """
    The invoking checkout, which the worktree is added to and removed from.
    """

    @classmethod
    def added_to(cls, origin: GitCommandRunner) -> ScratchWorktree:
        """
        :param origin: The checkout to add it to.
        :return: The worktree, detached at the checkout's commit, to be used as a context
            manager so it is removed again.
        """
        path = Path(tempfile.mkdtemp(prefix="basstler-worktree-"))
        origin.run("worktree", "add", "--quiet", "--detach", str(path), "HEAD")
        return cls(GitCommandRunner(working_directory=path), origin)

    def __enter__(self) -> GitCommandRunner:
        """:return: The runner to switch branches through."""
        return self.git

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """
        Remove the worktree, attempted so a failure never replaces an exception on its
        way out.
        """
        self.origin.attempt(
            "worktree", "remove", "--force", str(self.git.working_directory)
        )
