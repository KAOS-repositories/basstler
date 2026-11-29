"""
The desktop launcher that opens the locally served plan site in the browser.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from basstler.class_property import classproperty
from basstler.plan_site.environment import UserDirectoryVariable
from basstler.plan_site.locations import LauncherLocation, SiteTemplate
from basstler.render_common import TemplatePage
from basstler.text_file import TextFile

# %% the launcher


@dataclass(frozen=True)
class DesktopLauncher:
    """
    A desktop entry in the user's applications that opens an address in their browser.
    """

    url: str
    """
    The address it opens.
    """

    application_directory: Path
    """
    Where the desktop reads the user's own applications from.
    """

    @classproperty
    def listed_name(cls) -> str:
        """
        The name the desktop lists the launcher under, which searching the apps finds.
        """
        return "Basstler plans"

    @classmethod
    def for_current_user(
        cls, url: str, environment: Mapping[str, str] = os.environ
    ) -> DesktopLauncher:
        """
        :param url: The address it opens.
        :param environment: The environment naming the user's directories.
        :return: The launcher in the user's own data directory.
        """
        return cls(
            url,
            UserDirectoryVariable.DATA_HOME.directory(environment)
            / LauncherLocation.APPLICATIONS,
        )

    @property
    def entry_path(self) -> Path:
        """
        The desktop entry's file.
        """
        return self.application_directory / LauncherLocation.PLAN_SITE_ENTRY

    def render(self) -> str:
        """
        :return: The desktop entry's text.
        """
        return TemplatePage.render_named_template(
            SiteTemplate.LAUNCHER.name, name=self.listed_name, url=self.url
        ).strip()

    def install(self) -> None:
        """
        Write the desktop entry, replacing an earlier one.
        """
        self.application_directory.mkdir(parents=True, exist_ok=True)
        TextFile(self.entry_path).write(f"{self.render()}\n")
