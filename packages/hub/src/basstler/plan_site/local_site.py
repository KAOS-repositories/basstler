"""
The build of the locally served plan site, rebuilt when it is viewed and stale.
"""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from basstler.directory_tree import DirectoryTree

# %% building


class SiteBuild(ABC):
    """
    Writes the whole site into a directory.
    """

    @abstractmethod
    def build(self, output: Path) -> str | None:
        """
        :param output: The directory to write the site into, which does not exist.
        :return: ``None`` on success, otherwise why the build failed.
        """


# %% the current build


def start_in_a_thread(rebuild: Callable[[], None]) -> None:
    """
    Run *rebuild* on a thread of its own, which never keeps the process alive.
    """
    threading.Thread(target=rebuild, daemon=True).start()


@dataclass
class LocalSite:
    """
    The latest successful build, and why a later one failed.
    """

    site_build: SiteBuild
    """
    What builds the site.
    """

    directory: Path
    """
    Where each build gets a directory of its own.
    """

    stale_after: timedelta = timedelta(minutes=5)
    """
    How old the last attempt to build may be before a view builds again.
    """

    clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    """
    Tells the current time.
    """

    start_rebuild: Callable[[Callable[[], None]], None] = start_in_a_thread
    """
    Starts a rebuild without waiting for it to finish.
    """

    current: Path | None = field(default=None, init=False)
    """
    The directory of the build to serve, ``None`` before one succeeded.
    """

    built_at: datetime | None = field(default=None, init=False)
    """
    When :attr:`current` was built.
    """

    failure: str | None = field(default=None, init=False)
    """
    Why the last build failed, ``None`` when it succeeded.
    """

    attempted_at: datetime | None = field(default=None, init=False)
    """
    When the last build was started.
    """

    attempts: int = field(default=0, init=False)
    """
    How many builds were started.
    """

    rebuilding: bool = field(default=False, init=False)
    """
    Whether a rebuild started by :meth:`refresh_in_background` is still running.
    """

    state_lock: threading.Lock = field(default_factory=threading.Lock, init=False)
    """
    Held while deciding whether to build, never while building, so a view is never kept
    waiting by a rebuild.
    """

    build_lock: threading.Lock = field(default_factory=threading.Lock, init=False)
    """
    Held while building, so only one build runs at a time.
    """

    def refresh_if_stale(self) -> None:
        """
        Build at once when nothing was ever built; otherwise
        :meth:`refresh_in_background` when the last attempt is past :attr:`stale_after`.
        """
        if self.attempted_at is None:
            with self.build_lock:
                # A view that waited on another view's first build serves that one.
                if self.attempted_at is None:
                    self.build()
            return
        if self.clock() - self.attempted_at > self.stale_after:
            self.refresh_in_background()

    def refresh_in_background(self) -> None:
        """
        Start :meth:`rebuild` without waiting for it, unless a rebuild is running.
        """
        with self.state_lock:
            if self.rebuilding:
                return
            self.rebuilding = True
        self.start_rebuild(self.rebuild)

    def rebuild(self) -> None:
        """
        :meth:`refresh`, then mark the rebuild :meth:`refresh_in_background` started as
        finished.
        """
        self.refresh()
        with self.state_lock:
            self.rebuilding = False

    def refresh(self) -> None:
        """
        Build the site anew, keeping the current build when that fails.
        """
        with self.build_lock:
            self.build()

    def build(self) -> None:
        """
        Build the site into a directory of its own, and serve it once it succeeded.

        .. note:: The caller holds :attr:`build_lock`.
        """
        self.attempted_at = self.clock()
        self.attempts += 1
        output = self.directory / f"build-{self.attempts}"
        self.failure = self.site_build.build(output)
        if self.failure is not None:
            DirectoryTree(output).remove()
            return
        previous, self.current = self.current, output
        self.built_at = self.attempted_at
        # The previous build stays for requests still reading it.
        for older in self.directory.iterdir():
            if older not in (previous, self.current):
                DirectoryTree(older).remove()
