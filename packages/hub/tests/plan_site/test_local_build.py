"""
Tests for building the locally served site, in this process and in one of its own.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from basstler.plan_site.__main__ import SiteFile
from basstler.plan_site.hub import SiteAddress
from basstler.plan_site.local_build import (
    SubprocessSiteBuild,
    build_local_site,
)
from basstler.plan_site.local_repositories import RepositorySelection
from basstler.plan_site.local_server import LocalSiteServer
from basstler.text_file import TextFile

from basstler_testing.constants.site import SitePlan, SiteRepository, SiteSampleText
from basstler_testing.recorded_pull_requests import RecordedPullRequestSource


# %% building in this process


def test_the_local_build_renders_every_valid_plan_of_the_selected_repositories(
    dataset_remotes: Path, tmp_path: Path
):
    """
    The build renders each plan of a narrowed-to repository, as the published build
    does.
    """
    output = tmp_path / "site"

    build_local_site(
        RepositorySelection(
            narrowed_to=(SiteRepository.NOTES.value,),
            remote_root=str(dataset_remotes),
        ),
        SiteAddress(SiteSampleText.SITE_URL.value),
        RecordedPullRequestSource(),
        output,
    )

    plan_page = output / str(SiteRepository.NOTES.value) / SitePlan.FIRST
    assert (plan_page / SiteFile.PAGE).is_file()


def test_every_page_of_the_local_build_reads_github_through_the_server(
    dataset_remotes: Path, tmp_path: Path
):
    """
    The hub, each repository index and each plan page read pull request states through
    the local server, which reads them with the viewer's login, private ones included.
    """
    output = tmp_path / "site"
    address = SiteAddress(
        SiteSampleText.SITE_URL.value,
        LocalSiteServer.api_root_under(SiteSampleText.SITE_URL.value),
    )

    build_local_site(
        RepositorySelection(
            narrowed_to=(SiteRepository.NOTES.value,),
            remote_root=str(dataset_remotes),
        ),
        address,
        RecordedPullRequestSource(),
        output,
    )

    repository = output / str(SiteRepository.NOTES.value)
    pages = [
        output / SiteFile.PAGE,
        repository / SiteFile.PAGE,
        repository / SitePlan.FIRST / SiteFile.PAGE,
    ]
    assert [
        json.dumps(address.api_root) in TextFile(page).read() for page in pages
    ] == [
        True,
        True,
        True,
    ]


# %% building in a process of its own


def test_a_build_in_a_process_of_its_own_reports_nothing_when_it_succeeds(
    tmp_path: Path,
):
    """
    A build process that exits successfully reports no failure.
    """
    build = SubprocessSiteBuild((sys.executable, "-c", "pass"))

    assert build.build(tmp_path) is None


def test_a_failed_process_reports_the_end_of_its_error_output(tmp_path: Path):
    """
    A build process that fails reports what it printed last to its error output.
    """
    build = SubprocessSiteBuild((sys.executable, "-m", "basstler.no_such_module"))

    assert "basstler.no_such_module" in build.build(tmp_path)
