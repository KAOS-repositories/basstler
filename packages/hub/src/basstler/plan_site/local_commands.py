"""
The ``basstler plan-site`` commands: serving the plan site on this computer.
"""

from __future__ import annotations

import os
import sys
import threading
import webbrowser
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import timedelta
from enum import Enum, StrEnum
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter

from basstler.git.commands import GitCommandRunner
from basstler.git.remote_branch import RemoteBranch
from basstler.github.login_lending import GitHubLoginLendingRunner
from basstler.github.basstler_project import BasstlerProject
from basstler.github.release_version import PublishedReleases, ReleaseVersion
from basstler.github.remote import GitHubRemote
from basstler.github.repository import Repository
from basstler.github.repository_option import RepositoryArguments, RepositoryOption
from basstler.package_map import Distribution
from basstler.plan_site import local_build
from basstler.plan_site.desktop_launcher import (
    DesktopLauncher,
    SiteLauncher,
    StartMenuShortcut,
)
from basstler.environment import UserDirectoryVariable
from basstler.plan_site.exceptions import LocalSitePortTaken
from basstler.plan_site.hub import PlanHub
from basstler.plan_site.local_build import LocalBuildOption
from basstler.plan_site.local_server import LocalSiteServer
from basstler.plan_site.local_site import LocalSite
from basstler.plan_site.locations import LocalBuildLocation, SiteProjectLocation
from basstler.plan_site.release_notice import ReleaseNotice
from basstler.plan_site.logon_task import LogonTaskService
from basstler.plan_site.user_service import SystemdUserService, UserService
from basstler.program_call import ProgramCall
from basstler.shell_configuration import PersonalNotesSetting
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""

# %% what keeps the site at hand on this computer


@dataclass(frozen=True)
class LoginIntegration:
    """
    How one kind of desktop keeps a command running from every login and lists a
    launcher among the user's apps.
    """

    service_kind: type[UserService]
    """
    The service that keeps the command running.
    """

    launcher_kind: type[SiteLauncher]
    """
    The launcher the desktop lists.
    """


class Desktop(LoginIntegration, Enum):
    """
    The kinds of desktop the plan site can be installed on.
    """

    FREEDESKTOP = SystemdUserService, DesktopLauncher
    """
    A desktop following the freedesktop.org standards, as Linux ones do.
    """

    WINDOWS = LogonTaskService, StartMenuShortcut
    """
    Windows.
    """

    @classmethod
    def of_this_computer(cls) -> Desktop:
        """
        :return: The desktop of the computer this runs on.
        """
        return cls.WINDOWS if sys.platform == "win32" else cls.FREEDESKTOP


# %% the settings


class LocalSiteCommand(StrEnum):
    """
    The ``plan-site`` commands, by name.
    """

    SERVE = "serve"
    """
    Serve the site until stopped.
    """

    INSTALL_SERVICE = "install-service"
    """
    Keep the site served from every login, with a launcher that opens it.
    """

    OPEN = "open"
    """
    Open the served site in the browser.
    """

    UPDATE_SERVICE = "update-service"
    """
    Move the installed service onto this release.
    """


class ServeOption(StrEnum):
    """
    The options the installed service passes back to ``serve``.
    """

    PORT = "--port"
    STALE_AFTER_MINUTES = "--stale-after-minutes"
    REGISTRY = "--registry"
    REPOSITORY = "--repository"


@Parameter(name="*")
@dataclass(frozen=True)
class ServeSettings:
    """
    How the plan site is served on this computer.
    """

    port: int = 8765
    """
    The port on 127.0.0.1 the site is served from.
    """

    stale_after_minutes: float = 5
    """
    How old a build may be before viewing a page builds again.
    """

    registry: RepositoryOption = None
    """
    The repository whose notes hold the hub file, by default the one this checkout's
    notes name.
    """

    repository: RepositoryArguments = ()
    """
    The only repositories to show; by default every one you can read that has plans, and
    the hub's.
    """

    @staticmethod
    def registry_of_checkout(project_root: Path) -> Repository | None:
        """
        :param project_root: The directory the command runs in.
        :return: The registry the checkout's notes name, ``None`` when it is no
            checkout or its notes hold no hub file.
        """
        git = GitCommandRunner(project_root)
        if not git.attempt("rev-parse", "--git-dir").succeeded:
            return None
        notes_remote = PersonalNotesSetting.REMOTE.resolve(project_root, os.environ)
        if git.configured_remote_url(notes_remote) is None:
            return None
        notes_branch = RemoteBranch(
            GitHubRemote(GitHubLoginLendingRunner(project_root), notes_remote),
            PersonalNotesSetting.BRANCH.resolve(project_root, os.environ),
        )
        hub = PlanHub.from_yaml(notes_branch.read_latest(SiteProjectLocation.PLAN_HUB))
        if hub is None or hub.registry is None:
            return None
        return Repository.parse(hub.registry)

    def builds_directory(self, environment: Mapping[str, str] = os.environ) -> Path:
        """
        :param environment: The environment naming the user's cache directory.
        :return: Where the server on :attr:`port` keeps its builds across restarts.
        """
        return (
            UserDirectoryVariable.CACHE_HOME.directory(environment)
            / LocalBuildLocation.BUILDS
            / f"port-{self.port}"
        )

    def selection_options(self) -> tuple[str, ...]:
        """
        :return: The options choosing the repositories, as the build takes them.
        """
        registry = (
            () if self.registry is None else (ServeOption.REGISTRY, str(self.registry))
        )
        narrowed = tuple(
            word
            for repository in self.repository
            for word in (ServeOption.REPOSITORY, str(repository))
        )
        return (*registry, *narrowed)

    def service_command(self) -> ProgramCall:
        """
        :return: The command that serves with these settings from any directory.
        """
        return ProgramCall(
            sys.executable,
            (
                *self.module_options(),
                LocalSiteCommand.SERVE,
                ServeOption.PORT,
                str(self.port),
                ServeOption.STALE_AFTER_MINUTES,
                f"{self.stale_after_minutes:g}",
                *self.selection_options(),
            ),
        )

    @staticmethod
    def module_options() -> tuple[str, ...]:
        """
        :return: What the interpreter is started with to run this module's commands.
        """
        return ("-m", __spec__.name)

    @classmethod
    def from_service_command(cls, command: ProgramCall) -> ServeSettings:
        """
        :param command: A command :meth:`service_command` made.
        :return: The settings it serves with.
        """
        served = command.arguments[len(cls.module_options()) :]
        _, bound, _ = plan_site_app.parse_args(list(served))
        return bound.kwargs.get("settings", cls())

    def served_by(self, service: UserService) -> bool:
        """
        :return: Whether *service* runs now and serves :attr:`port`, so installing it
            anew frees that port.
        """
        if not service.is_active():
            return False
        installed = service.installed_command()
        # A running service that cannot be read is trusted to be on its port.
        return (
            installed is None or self.from_service_command(installed).port == self.port
        )

    def with_checkout_registry(self) -> ServeSettings:
        """
        :return: These settings, naming the current checkout's registry when none was
            given.
        """
        if self.registry is not None:
            return self
        return replace(self, registry=self.registry_of_checkout(Path.cwd()))


# %% the commands

plan_site_app = App(
    name="plan-site",
    help="Serve the plan site on this computer, private repositories included.",
)
"""
The ``plan-site`` command group.
"""


@plan_site_app.command(name=LocalSiteCommand.SERVE)
def serve(*, settings: Annotated[ServeSettings | None, Parameter()] = None) -> None:
    """
    Serve the plan site on 127.0.0.1 until stopped, from the last build kept on disk
    while a new one is built.

    A page view rebuilds a stale site; the page's Refresh button rebuilds at once.

    :param settings: How to serve it; :class:`ServeSettings`' defaults when none is
        given.
    :raises LocalSitePortTaken: If another server listens on its port.
    """
    settings = (settings or ServeSettings()).with_checkout_registry()
    if LocalSiteServer.port_is_taken(settings.port):
        raise LocalSitePortTaken(settings.port)
    build = local_build.SubprocessSiteBuild(
        (
            sys.executable,
            "-m",
            local_build.__name__,
            LocalBuildOption.SITE_URL,
            LocalSiteServer.url_on_port(settings.port),
            *settings.selection_options(),
        )
    )
    site = LocalSite(
        build,
        settings.builds_directory(),
        stale_after=timedelta(minutes=settings.stale_after_minutes),
    )
    notice = ReleaseNotice(
        ReleaseVersion.installed(Distribution.HUB),
        PublishedReleases(
            GitCommandRunner(Path.cwd()), BasstlerProject.repository.clone_url
        ),
    )
    threading.Thread(target=notice.keep_checking, daemon=True).start()
    with LocalSiteServer(site, settings.port, release_notice=notice) as server:
        site.start()
        logger.info(f"The plan site is served at {server.url}")
        server.serve_forever()


@plan_site_app.command(name=LocalSiteCommand.INSTALL_SERVICE)
def install_service(
    *, settings: Annotated[ServeSettings | None, Parameter()] = None
) -> None:
    """
    Keep ``serve`` running as a service of the user's own, from now and at every login,
    and add a launcher that opens it to the desktop's apps.

    The service is a systemd user unit, and on Windows a Task Scheduler task.

    :param settings: How the service serves; :class:`ServeSettings`' defaults when none
        is given.
    :raises LocalSitePortTaken: If a server other than the installed service listens on
        its port.
    """
    settings = (settings or ServeSettings()).with_checkout_registry()
    desktop = Desktop.of_this_computer()
    service = desktop.service_kind.for_current_user(
        settings.service_command(), ReleaseVersion.installed(Distribution.HUB)
    )
    if LocalSiteServer.port_is_taken(settings.port) and not settings.served_by(service):
        raise LocalSitePortTaken(settings.port)
    service.install()
    url = LocalSiteServer.url_on_port(settings.port)
    launcher = desktop.launcher_kind.for_current_user(url)
    launcher.install()
    logger.info(
        f"Installed the service; the plan site is served at {url}. Open it from your "
        f"apps as '{launcher.listed_name}', or with: {sys.executable} -m "
        f"{__spec__.name} {LocalSiteCommand.OPEN}"
    )


@plan_site_app.command(name=LocalSiteCommand.UPDATE_SERVICE)
def update_service() -> None:
    """
    Serve the installed service from this interpreter when it serves an older release or
    its interpreter is gone, with the settings and ``PATH`` it had.

    :raises UserServiceInstallError: If the service's controller refuses to restart it.
    :raises LocalSitePortTaken: If a server the service does not run listens on its
        port, so the service moved would find it taken.
    """
    release = ReleaseVersion.installed(Distribution.HUB)
    installed = Desktop.of_this_computer().service_kind.installed_for_current_user()
    if release is None or installed is None or not installed.should_move_to(release):
        return
    settings = ServeSettings.from_service_command(installed.command)
    if LocalSiteServer.port_is_taken(settings.port) and not settings.served_by(
        installed
    ):
        raise LocalSitePortTaken(settings.port)
    replace(installed, command=settings.service_command(), release=release).install()
    logger.info(
        f"moved the local site's service from {installed.release or 'an unknown release'} "
        f"to {release}, run by {sys.executable}"
    )


@plan_site_app.command(name=LocalSiteCommand.OPEN)
def open_site(*, port: int = ServeSettings.port) -> None:
    """
    Open the plan site served on this computer in the browser.

    :param port: The port it is served from.
    """
    webbrowser.open(LocalSiteServer.url_on_port(port))


if __name__ == "__main__":
    plan_site_app()
