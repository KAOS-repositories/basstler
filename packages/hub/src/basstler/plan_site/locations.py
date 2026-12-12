"""
The files and directories the plan site names.
"""

from __future__ import annotations

from pathlib import Path

from basstler.locations import (
    INSTALLED_PACKAGE,
    PathEnumeration,
    ProjectFile,
    ProjectLocation,
    ShippedPath,
    ActionsWorkflowFile,
    WorkflowLocation,
)


class SiteTemplate(PathEnumeration):
    """
    The templates the plan site's pages and stylesheet are rendered from.
    """

    STYLESHEET = INSTALLED_PACKAGE.shipped(ShippedPath.TEMPLATES / "site.css")
    """
    The one stylesheet every page of the site links.
    """

    LAYOUT = INSTALLED_PACKAGE.shipped(ShippedPath.TEMPLATES / "site_layout.html")
    """
    The document every page of the site fills in.
    """

    PARTS = INSTALLED_PACKAGE.shipped(ShippedPath.TEMPLATES / "site_parts.html")
    """
    The markup the site's pages share: progress cards, the health banner, dependency
    chips and action buttons.
    """

    HUB = INSTALLED_PACKAGE.shipped(ShippedPath.TEMPLATES / "hub.html")
    """
    The hub: a card per repository.
    """

    REPOSITORY_INDEX = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "site_index.html"
    )
    """
    One repository's index: a card per plan.
    """

    RANKING_PARTS = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "site_ranking_parts.html"
    )
    """
    The hub's view of the ranking of what to work on next: the day's tasks, the ranked
    list by kind and the work waiting on someone else.
    """

    RANKING_SCRIPT = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "site_ranking.js"
    )
    """
    The hub's script that switches its tabs and keeps its ranking current.
    """

    COPY_COMMAND_SCRIPT = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "site_copy_command.js"
    )
    """
    The script that copies a command to the clipboard and says whether it did.
    """

    PLAN = INSTALLED_PACKAGE.shipped(ShippedPath.TEMPLATES / "site_plan.html")
    """
    One plan's page: a column per wave, a card per item.
    """

    PLAN_SCRIPT = INSTALLED_PACKAGE.shipped(ShippedPath.TEMPLATES / "site_plan.js")
    """
    A plan page's behaviour: copying an item's commands, choosing a model, revealing an
    item.
    """

    LIVE_STATE_SCRIPT = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "site_live_state.js"
    )
    """
    The script every site page reads a pull request's live state from GitHub's answer
    with, and re-checks with when the tab is shown again.
    """

    LIVE_PROGRESS_SCRIPT = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "site_live_progress.js"
    )
    """
    The hub's and repository indexes' script that recounts every progress card from
    each repository's pull request listing.
    """

    PLAN_PULL_REQUEST_RECHECK_SCRIPT = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "site_plan_pull_request_recheck.js"
    )
    """
    The plan page's script that reads every pull request's state from GitHub in the
    browser, and shows when the page was last refreshed.
    """

    LOCAL_BUILD_STATUS = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "local_build_status.html"
    )
    """
    The build's status every locally served page shows in its top right corner: when
    the site was built, and the Refresh button that builds it anew.
    """

    USER_SERVICE = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "plan_site_user_service.service"
    )
    """
    The systemd user unit that keeps the locally served site running.
    """

    LAUNCHER = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "plan_site_launcher.desktop"
    )
    """
    The desktop entry that opens the locally served site in the browser.
    """

    LOGON_TASK = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "plan_site_logon_task.xml"
    )
    """
    The Task Scheduler task that keeps the locally served site running on Windows.
    """

    END_LOGON_TASK = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "plan_site_end_logon_task.ps1"
    )
    """
    The PowerShell script ending a running task together with every process it started.
    """

    START_MENU_SHORTCUT = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "plan_site_start_menu_shortcut.url"
    )
    """
    The Internet shortcut that opens the locally served site in the browser on Windows.
    """

    REPOSITORIES_WITH_PLANS = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "repositories_with_plans.graphql"
    )
    """
    The query listing the repositories the viewer owns or collaborates on, and whether
    their notes hold plans.
    """

    VIEWER_ORGANIZATIONS = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "viewer_organizations.graphql"
    )
    """
    The query listing the organizations the viewer is a member of.
    """

    ORGANIZATION_REPOSITORIES_WITH_PLANS = INSTALLED_PACKAGE.shipped(
        ShippedPath.TEMPLATES / "organization_repositories_with_plans.graphql"
    )
    """
    The query listing an organization's repositories, and whether their notes hold plans.
    """


class UserServiceLocation(PathEnumeration):
    """
    Where systemd reads a user's units from, relative to their configuration directory.
    """

    UNIT_DIRECTORY = Path("systemd") / "user"
    """
    The directory holding the user's units.
    """

    PLAN_SITE_UNIT = Path("basstler-plan-site.service")
    """
    The unit that serves the plan site.
    """


class LogonTaskLocation(PathEnumeration):
    """
    Where the Windows service keeps its files, relative to the user's configuration
    directory.
    """

    DIRECTORY = Path("basstler") / "plan-site"
    """
    The directory holding the service's files.
    """

    DEFINITION = Path("basstler-plan-site.xml")
    """
    The task as the Task Scheduler registers it, named as the task is.
    """

    RECORD = Path("installed-service.json")
    """
    The command and release the registered task was installed with.
    """


class LauncherLocation(PathEnumeration):
    """
    Where the desktop reads a user's launchers from, relative to their data directory,
    or on Windows to their roaming application data.
    """

    START_MENU_PROGRAMS = Path("Microsoft") / "Windows" / "Start Menu" / "Programs"
    """
    The directory holding the shortcuts the user's own Start Menu lists.
    """

    APPLICATIONS = Path("applications")
    """
    The directory holding the user's own desktop entries.
    """

    PLAN_SITE_ENTRY = Path("basstler-plans.desktop")
    """
    The desktop entry that opens the locally served plan site.
    """


class LocalBuildLocation(PathEnumeration):
    """
    Where the locally served site keeps its builds across restarts.
    """

    BUILDS = Path("basstler") / "plan-site"
    """
    The directory, under the user's cache directory, holding one directory per port.
    """

    RECORDED_BUILD = Path("current-build.json")
    """
    The record of the build to serve, inside a port's directory.
    """

    UNFINISHED_RECORD = Path("current-build.json.partial")
    """
    The new record while it is written, which then replaces :attr:`RECORDED_BUILD`.
    """


class SiteWorkflowLocation(ActionsWorkflowFile):
    """
    The workflows that build the plan site.
    """

    PLAN_SITE_BUILD = WorkflowLocation.DIRECTORY / "plan-site-build.yml"
    """
    basstler's reusable workflow that builds and deploys the plan site.
    """

    PLAN_SITE_DISPATCH = WorkflowLocation.DIRECTORY / "plan-site-dispatch.yml"
    """
    The workflow on a notes branch that starts :attr:`~basstler.locations.WorkflowLocation.PLAN_SITE` on every push to it.
    """

    PLAN_SITE_MERGE = WorkflowLocation.DIRECTORY / "plan-site-merge.yml"
    """
    The workflow on a notes repository's default branch that starts :attr:`~basstler.locations.WorkflowLocation.PLAN_SITE`
    whenever a pull request merges.
    """


class SiteProjectLocation(ProjectFile):
    """
    The plan site's files on the personal-notes branch.
    """

    PLAN_HUB = ProjectLocation.PLANS / "_hub.yaml"
    """
    The plan hub file: the site's address and every repository it publishes.

    Mirrors ``PLAN_HUB_PATH`` in ``resolve-personal-notes-config.sh``.
    """
