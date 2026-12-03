"""
What a session following one of the plugin's skills reads before its first step.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from basstler.class_property import classproperty
from basstler.locations import SkillLocation
from basstler.playbook.skill import MarkdownMarkup
from basstler.regular_expression import Anchor, CharacterSet, RegularExpression
from basstler.text_file import TextFile
from basstler_testing.constants.paths import RepositoryLocation, SkillDirectory
from basstler_testing.constants.patterns import DocumentGroup, MarkdownLinkPattern

# %% a skill and the skill it extends


@dataclass(frozen=True)
class SkillReading:
    """
    A shipped skill's instructions, followed by its base's when it extends another
    skill.
    """

    directory: SkillDirectory
    """
    The skill's directory under the plugin.
    """

    @classproperty
    def base_link_pattern(cls) -> re.Pattern[str]:
        """
        The generated line linking the skill a skill extends, capturing the link's
        target.
        """
        return RegularExpression.sequence(
            Anchor.LINE_START,
            MarkdownMarkup.EXTENSION_MARKER,
            CharacterSet.any_except("`").one_or_more(),
            "`",
            MarkdownLinkPattern.target(),
        ).compiled()

    @property
    def instructions_path(self) -> Path:
        """
        The skill's own ``SKILL.md``.
        """
        return RepositoryLocation.PLUGIN / self.directory / SkillLocation.INSTRUCTIONS

    @property
    def text(self) -> str:
        """
        The skill's instructions, and after them its base's, if it names one.
        """
        own = TextFile(self.instructions_path).read()
        base_link = self.base_link_pattern.search(own)
        if base_link is None:
            return own
        base = self.instructions_path.parent / base_link[DocumentGroup.LINK_TARGET]
        return own + TextFile(base).read()
