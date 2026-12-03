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

# %% a skill, the skill it extends and its parts


@dataclass(frozen=True)
class SkillReading:
    """
    A shipped skill's instructions, followed by its base's reading when it extends
    another skill, then by the documents of the parts it mixes in.
    """

    directory: SkillDirectory
    """
    The skill's directory under the plugin.
    """

    @classproperty
    def generated_link_pattern(cls) -> re.Pattern[str]:
        """
        A generated line linking the skill a skill extends or a part it mixes in,
        capturing the link's target.
        """
        return RegularExpression.sequence(
            Anchor.LINE_START,
            RegularExpression.either(
                MarkdownMarkup.EXTENSION_MARKER, MarkdownMarkup.PART_MARKER
            ),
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
        The skill's instructions, then every document its generated lines link, the
        base's own generated links followed in turn.
        """
        return self.reading_of(self.instructions_path)

    def reading_of(self, document: Path) -> str:
        """
        :param document: A skill's ``SKILL.md`` or a part's document.
        :return: The document, then the reading of each document its generated lines
            link, once each.
        """
        text = TextFile(document).read()
        targets = dict.fromkeys(
            match[DocumentGroup.LINK_TARGET]
            for match in self.generated_link_pattern.finditer(text)
        )
        return text + "".join(
            self.reading_of(document.parent / target) for target in targets
        )
