"""
Telling the viewer of the local site that a newer basstler release is out.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import timedelta

from basstler.github.release_version import PublishedReleases, ReleaseVersion

# %% the notice


@dataclass
class ReleaseNotice:
    """
    The release serving the site, and the newest one seen published.
    """

    served_release: ReleaseVersion | None
    """
    The release serving the site, ``None`` for a build that is no release.
    """

    published: PublishedReleases
    """
    The releases basstler has published.
    """

    check_every: timedelta = field(default=timedelta(hours=1))
    """
    How long :meth:`keep_checking` waits between two reads of the published releases.
    """

    newest_published: ReleaseVersion | None = None
    """
    The newest release the last check read, ``None`` before one read any.
    """

    @property
    def newer_release(self) -> ReleaseVersion | None:
        """
        The newest published release when it is newer than the one serving the site.
        """
        if self.served_release is None or self.newest_published is None:
            return None
        if self.newest_published <= self.served_release:
            return None
        return self.newest_published

    def check(self) -> None:
        """
        Read the newest published release, keeping the last one read when unreachable.
        """
        self.newest_published = (
            self.published.latest_if_reachable() or self.newest_published
        )

    def keep_checking(self) -> None:
        """
        Check now and every :attr:`check_every`, for as long as the process runs.
        """
        while True:
            self.check()
            time.sleep(self.check_every.total_seconds())
