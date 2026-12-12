"""
Write the plan site workflow as this release writes it when the site repository holds an
older one, such as one calling basstler's build where it no longer lives.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.plan_site.site_workflow_refresh
"""

from __future__ import annotations

from pathlib import Path

from cyclopts import App

from basstler.exit_codes import StackExitCode
from basstler.git.commands import GitCommandRunner
from basstler.github.basstler_project import BasstlerProject
from basstler.github.release_version import PublishedReleases, ReleaseVersion
from basstler.plan_site.build_start import recorded_site
from basstler.plan_site.publication import clone_publication
from basstler.standard_streams import StandardStreamHandler
from basstler.upstream_reviews.action.branch import BasstlerSource

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

app = App(help=__doc__)
"""
The command, which takes no arguments.
"""


@app.default
def refresh_site_workflow() -> StackExitCode:
    """
    Print what was written once the site workflow is brought up to date, and nothing
    when the site repository holds the current one or none, no plan site lists this
    repository, or a newer release than this one is published, whose workflow this one
    would revert.

    :return: :attr:`StackExitCode.SUCCESS`.
    """
    site = recorded_site()
    if site is None:
        return StackExitCode.SUCCESS
    releases = PublishedReleases(
        GitCommandRunner(Path.cwd()), BasstlerProject.repository.clone_url
    )
    if releases.is_ahead_of(ReleaseVersion.installed()):
        return StackExitCode.SUCCESS
    if not clone_publication(
        BasstlerSource.LATEST_RELEASE.value, site.repository.full_name
    ).refresh_site_workflow():
        return StackExitCode.SUCCESS
    logger.info(
        f"the site workflow on {site.repository.full_name} was out of date, so its "
        "builds could fail; it now calls basstler's current build"
    )
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    app()
