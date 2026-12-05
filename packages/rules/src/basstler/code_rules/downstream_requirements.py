"""
Finds a distribution's requirement of a distribution that requires basstler.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import override

from basstler.class_property import classproperty
from basstler.code_rules.checker import CheckedFile, CodeRuleChecker, CodeRuleViolation
from basstler.code_rules.package_boundaries import InstalledLibraries
from basstler.locations import PackageLocation
from basstler.package_map import DistributionMetadata, Workspace
from basstler.text_file import TextFile

# %% distributions built on basstler


class DownstreamDistribution(StrEnum):
    """
    A distribution that requires basstler, by its canonical name, so no basstler
    distribution may require it.
    """

    KRROOD_DEVELOPMENT_TOOLS = "krrood-development-tools"
    """
    krrood's development tools, built on basstler's code rules.
    """


class TomlQuote(StrEnum):
    """
    A quotation mark a TOML string is written between.
    """

    BASIC = '"'
    """
    The quote of a basic string, which reads escapes.
    """

    LITERAL = "'"
    """
    The quote of a literal string, which reads none.
    """


# %% the checker


@dataclass(frozen=True)
class DownstreamRequirementChecker(CodeRuleChecker):
    """
    Reports a distribution's requirement of a :class:`DownstreamDistribution`.
    """

    workspace: Workspace = field(
        default_factory=lambda: Workspace(PackageLocation.SOURCE_TREE.value)
    )
    """
    The distributions checked; any other ``pyproject.toml`` is not.
    """

    @classproperty
    @override
    def checked_file(cls) -> CheckedFile:
        """
        Distribution metadata, where :meth:`CodeRuleChecker.checked_file` reads Python.
        """
        return CheckedFile.DISTRIBUTION_METADATA

    def violations(self, path: Path) -> Iterator[CodeRuleViolation]:
        if path.resolve().parent not in {
            directory.resolve() for directory in self.workspace.package_directories
        }:
            return
        text = TextFile(path).read()
        metadata = DistributionMetadata.from_json(tomllib.loads(text))
        lines = text.splitlines()
        for requirement in metadata.requirements:
            name = InstalledLibraries.canonical_distribution_name(
                requirement.distribution_name
            )
            if name not in set(DownstreamDistribution):
                continue
            line = next(
                number
                for number, line_text in enumerate(lines, start=1)
                if any(
                    f"{quote}{requirement.text}{quote}" in line_text
                    for quote in TomlQuote
                )
            )
            yield CodeRuleViolation(
                path,
                line,
                line,
                f"{metadata.project.name} requires {name}, which requires basstler; "
                "drop the requirement and keep what it provides in basstler or "
                "krrood-core",
            )
