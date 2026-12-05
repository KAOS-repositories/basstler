"""
Tests for :mod:`basstler.code_rules.checker`: running checkers over the files of the
kind each reads and the code a staged change touches.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import override

import pytest

from basstler.class_property import classproperty
from basstler.code_rules.checker import (
    CheckedFile,
    CodeRuleChecker,
    CodeRulesCheck,
    CodeRuleViolation,
    StagedLines,
)
from basstler.code_rules.prose_length import ProseLengthChecker
from basstler.git.commands import GitCommandRunner

from basstler_testing.constants.paths import DownstreamRequirementSnippet, ProseSnippet

# %% the staged change


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    """
    :return: A git repository whose one commit holds an overlong module docstring.
    """
    for arguments in (
        ["init", "--quiet"],
        ["config", "user.name", "Tester"],
        ["config", "user.email", "tester@example.com"],
    ):
        subprocess.run(["git", *arguments], cwd=tmp_path, check=True)
    shutil.copy(ProseSnippet.OVERLONG_MODULE_DOCSTRING, tmp_path / "module.py")
    subprocess.run(["git", "add", "module.py"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "--quiet", "-m", "Add"], cwd=tmp_path, check=True)
    return tmp_path


def test_only_code_the_staged_change_touches_is_reported(repository):
    """
    The committed overlong module docstring is left alone; the overlong attribute
    docstring the staged change appends is reported.
    """
    path = repository / "module.py"
    committed_lines = len(path.read_text(encoding="utf-8").splitlines())
    with path.open("a", encoding="utf-8") as source:
        source.write(
            f"\n{ProseSnippet.OVERLONG_ATTRIBUTE_DOCSTRING.read_text(encoding='utf-8')}"
        )
    subprocess.run(["git", "add", "module.py"], cwd=repository, check=True)
    check = CodeRulesCheck(
        (ProseLengthChecker(),), StagedLines(GitCommandRunner(repository))
    )

    violations = check.violations([path])

    assert [violation.first_line > committed_lines for violation in violations] == [
        True
    ]


def test_code_a_staged_move_carries_over_unchanged_is_not_reported(repository):
    """
    Moving the module keeps its committed overlong docstring out of the check.
    """
    subprocess.run(["git", "mv", "module.py", "moved.py"], cwd=repository, check=True)
    check = CodeRulesCheck(
        (ProseLengthChecker(),), StagedLines(GitCommandRunner(repository))
    )

    violations = check.violations([repository / "moved.py"])

    assert violations == []


# %% the kind of file each checker reads


@dataclass(frozen=True)
class EveryFileReportingChecker(CodeRuleChecker):
    """
    Reports the first line of every file it is given.
    """

    def violations(self, path: Path) -> Iterator[CodeRuleViolation]:
        yield CodeRuleViolation(path, 1, 1, "given")


@dataclass(frozen=True)
class EveryMetadataReportingChecker(EveryFileReportingChecker):
    """
    Reads distribution metadata, reporting the first line of every file it is given.
    """

    @classproperty
    @override
    def checked_file(cls) -> CheckedFile:
        return CheckedFile.DISTRIBUTION_METADATA


def test_each_file_is_given_only_to_the_checkers_reading_its_kind():
    """
    A Python file goes to the checker reading Python sources, a ``pyproject.toml`` to
    the one reading distribution metadata.
    """
    python_checker = EveryFileReportingChecker()
    metadata_checker = EveryMetadataReportingChecker()
    python_source = ProseSnippet.OVERLONG_MODULE_DOCSTRING.value
    metadata = DownstreamRequirementSnippet.SIBLING_PINS.value

    given = {
        checker: [
            violation.path
            for violation in CodeRulesCheck((checker,)).violations(
                [python_source, metadata]
            )
        ]
        for checker in (python_checker, metadata_checker)
    }

    assert given == {python_checker: [python_source], metadata_checker: [metadata]}
