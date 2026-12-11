"""
The launchers among the user's apps that open the locally served plan site in the
browser.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from basstler.class_property import classproperty
from basstler.environment import UserDirectoryVariable
from basstler.plan_site.locations import LauncherLocation, SiteTemplate
from basstler.render_common import TemplatePage
from basstler.text_file import TextFile

# %% the launcher


@dataclass(frozen=True)
class SiteLauncher(ABC):
    """
    A file among the user's applications that opens an address in their browser.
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

    @classproperty
    @abstractmethod
    def template(cls) -> SiteTemplate:
        """
        The template the launcher's file is rendered from.
        """

    @classmethod
    @abstractmethod
    def for_current_user(
        cls, url: str, environment: Mapping[str, str] = os.environ
    ) -> Self:
        """
        :param url: The address it opens.
        :param environment: The environment naming the user's directories.
        :return: The launcher where the user's own desktop reads applications from.
        """

    @property
    @abstractmethod
    def entry_path(self) -> Path:
        """
        The launcher's file.
        """

    def render(self) -> str:
        """
        :return: The text of the launcher's file.
        """
        return TemplatePage.render_named_template(
            self.template.name, name=self.listed_name, url=self.url
        ).strip()

    def install(self) -> None:
        """
        Write the launcher's file, replacing an earlier one.
        """
        self.application_directory.mkdir(parents=True, exist_ok=True)
        TextFile(self.entry_path).write(f"{self.render()}\n")


# %% the desktop entry


class DesktopLauncher(SiteLauncher):
    """
    A freedesktop.org desktop entry in the user's applications.
    """

    @classproperty
    def template(cls) -> SiteTemplate:
        return SiteTemplate.LAUNCHER

    @classmethod
    def for_current_user(
        cls, url: str, environment: Mapping[str, str] = os.environ
    ) -> Self:
        return cls(
            url,
            UserDirectoryVariable.DATA_HOME.directory(environment)
            / LauncherLocation.APPLICATIONS,
        )

    @property
    def entry_path(self) -> Path:
        return self.application_directory / LauncherLocation.PLAN_SITE_ENTRY


# %% the Start Menu shortcut


class StartMenuShortcut(SiteLauncher):
    """
    An Internet shortcut in the user's own Start Menu on Windows, which lists it by its
    file's name.
    """

    @classproperty
    def template(cls) -> SiteTemplate:
        return SiteTemplate.START_MENU_SHORTCUT

    @classmethod
    def for_current_user(
        cls, url: str, environment: Mapping[str, str] = os.environ
    ) -> Self:
        return cls(
            url,
            UserDirectoryVariable.ROAMING_APPLICATION_DATA.directory(environment)
            / LauncherLocation.START_MENU_PROGRAMS,
        )

    @property
    def entry_path(self) -> Path:
        return self.application_directory / f"{self.listed_name}.url"
