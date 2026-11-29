"""
Tests for telling the viewer of the local site that a newer release is out.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from basstler.github.release_version import PublishedReleases, ReleaseVersion
from basstler.plan_site.release_notice import ReleaseNotice

# %% the newer release


@dataclass(frozen=True)
class FixedReleases(PublishedReleases):
    """
    Published releases whose latest is fixed, without reaching any repository.
    """

    newest: ReleaseVersion | None = None
    """
    The release reported as the latest.
    """

    def latest_if_reachable(self) -> ReleaseVersion | None:
        return self.newest


def notice_after_one_check(
    served: ReleaseVersion | None, newest: ReleaseVersion | None
) -> ReleaseNotice:
    """
    :return: A notice for a site serving *served*, having seen *newest* published.
    """
    notice = ReleaseNotice(served, FixedReleases(None, "", newest))
    notice.check()
    return notice


@pytest.mark.parametrize(
    ("served", "newest", "newer"),
    [
        (ReleaseVersion(4, 7, 0), ReleaseVersion(4, 8, 0), ReleaseVersion(4, 8, 0)),
        (ReleaseVersion(4, 8, 0), ReleaseVersion(4, 8, 0), None),
        (ReleaseVersion(4, 8, 0), None, None),
        (None, ReleaseVersion(4, 8, 0), None),
    ],
    ids=["behind", "current", "unreachable", "not a release"],
)
def test_a_newer_release_is_named_only_when_one_is_published(
    served: ReleaseVersion | None,
    newest: ReleaseVersion | None,
    newer: ReleaseVersion | None,
):
    """
    The notice names the published release only when it is newer than the one served.
    """
    assert notice_after_one_check(served, newest).newer_release == newer


def test_before_the_first_check_no_newer_release_is_named():
    """
    Until the releases are read, nothing is said.
    """
    notice = ReleaseNotice(ReleaseVersion(4, 7, 0), FixedReleases(None, "", None))

    assert notice.newer_release is None
