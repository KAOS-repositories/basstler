"""
Finds command lines that post an issue, a comment or a review through GitHub's command
line, instead of sending a write built from a :class:`basstler.github.post.GitHubPost`.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import override

import libcst
from libcst import matchers

from basstler.class_property import classproperty
from basstler.code_modification.patterns import CodePattern
from basstler.code_modification.positions import PositionedModule
from basstler.code_modification.syntax import ExpressionSyntax
from basstler.code_rules.checker import CodeRuleViolation
from basstler.code_rules.syntax_tree_checker import SyntaxTreeChecker

# %% the subcommands that post


class GitHubCommandLinePost(StrEnum):
    """
    The subcommands of GitHub's command line that post a body on GitHub.
    """

    ISSUE_COMMENT = "issue comment"
    """
    Comments on an issue or a pull request.
    """

    ISSUE_CREATION = "issue create"
    """
    Opens an issue.
    """

    PULL_REQUEST_COMMENT = "pr comment"
    """
    Comments on a pull request.
    """

    PULL_REQUEST_REVIEW = "pr review"
    """
    Reviews a pull request, with a body of its own.
    """

    @property
    def words(self) -> tuple[str, ...]:
        """
        The subcommand's words, as a command line lists them.
        """
        return tuple(self.split())


# %% the pattern


class CommandLineSequence(CodePattern):
    """
    A list or a tuple, the shapes a command line is written in.
    """

    @classproperty
    def matcher(cls) -> matchers.OneOf:
        return matchers.OneOf(matchers.List(), matchers.Tuple())


# %% the check


@dataclass(frozen=True)
class GitHubCommandLinePostChecker(SyntaxTreeChecker):
    """
    Finds lists and tuples holding, one after the other, the words of a
    :class:`GitHubCommandLinePost` subcommand.
    """

    @override
    def violations_of_module(
        self, path: Path, module: PositionedModule
    ) -> Iterator[CodeRuleViolation]:
        for occurrence in CommandLineSequence.found_in(module):
            sequence = libcst.ensure_type(occurrence.node, libcst.List | libcst.Tuple)
            words = tuple(
                ExpressionSyntax(element.value).literal_text
                for element in sequence.elements
            )
            for post in GitHubCommandLinePost:
                if not self.holds_in_order(words, post.words):
                    continue
                yield CodeRuleViolation(
                    path,
                    occurrence.location.start.line,
                    occurrence.location.end.line,
                    f"posts through `gh {post}`; send a NewIssue or IssueComment "
                    "built from a GitHubPost (basstler.github.post) instead",
                )

    @staticmethod
    def holds_in_order(
        words: tuple[str | None, ...], subcommand: tuple[str, ...]
    ) -> bool:
        """
        :param words: The literal text of each element of a command line, ``None`` for
            an element that is no literal.
        :param subcommand: The words of a subcommand.
        :return: Whether the command line holds the subcommand's words one after the
            other.
        """
        return any(
            words[start : start + len(subcommand)] == subcommand
            for start in range(len(words) - len(subcommand) + 1)
        )
