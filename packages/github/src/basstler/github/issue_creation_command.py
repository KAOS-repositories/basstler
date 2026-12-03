"""
A command line opening an issue through GitHub's command line, read for the repository,
body and issue type it gives.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum, StrEnum
from pathlib import Path

from basstler.bash import ShellMetacharacter, ShellQuote
from basstler.class_property import classproperty
from basstler.github.constants import GitHubExecutable
from basstler.github.repository import Repository
from basstler.regular_expression import (
    Anchor,
    CharacterClass,
    CharacterSet,
    RegularExpression,
    Separator,
    Wildcard,
)
from basstler.text_file import TextFile

# %% the command's words


class IssueCommandWord(StrEnum):
    """
    The words that make GitHub's command line open an issue, after its name.
    """

    ISSUE = "issue"
    """
    The group of the issue commands.
    """


class IssueCreationSubcommand(StrEnum):
    """
    The spellings of the subcommand opening an issue.
    """

    CREATE = "create"
    """
    Its name.
    """

    NEW = "new"
    """
    Its alias.
    """


@dataclass(frozen=True)
class CommandLineOption:
    """
    How an option is spelled on a command line, and whether a value follows it.
    """

    long_spelling: str
    """
    The option's name after two hyphens.
    """

    short_spelling: str | None
    """
    Its one-letter spelling after one hyphen, ``None`` when it has none.
    """

    takes_value: bool
    """
    Whether a value follows the option.
    """


class IssueCreationOption(CommandLineOption, Enum):
    """
    The options of the subcommand opening an issue; those taking a value are listed so
    that value is never read as an option.
    """

    REPOSITORY = ("--repo", "-R", True)
    """
    The repository the issue is opened in.
    """

    BODY = ("--body", "-b", True)
    """
    The issue's body.
    """

    BODY_FILE = ("--body-file", "-F", True)
    """
    The file the issue's body is read from.
    """

    ISSUE_TYPE = ("--type", None, True)
    """
    The issue's type.
    """

    BROWSER = ("--web", "-w", False)
    """
    Opens the issue in the browser, which offers the repository's forms.
    """

    EDITOR = ("--editor", "-e", False)
    """
    Writes the title and body in a text editor.
    """

    TITLE = ("--title", "-t", True)
    """
    The issue's title.
    """

    ASSIGNEE = ("--assignee", "-a", True)
    """
    Who the issue is assigned to.
    """

    LABEL = ("--label", "-l", True)
    """
    A label the issue carries.
    """

    MILESTONE = ("--milestone", "-m", True)
    """
    The milestone the issue belongs to.
    """

    PROJECT = ("--project", "-p", True)
    """
    A project the issue is added to.
    """

    TEMPLATE = ("--template", "-T", True)
    """
    The Markdown template the body starts from.
    """

    RECOVER = ("--recover", None, True)
    """
    The input of an earlier creation that failed.
    """

    @classmethod
    def spelled(cls, word: str) -> IssueCreationOption | None:
        """
        :param word: A word of a command line, without a value attached.
        :return: The option it spells, ``None`` when it spells none.
        """
        return next(
            (
                option
                for option in cls
                if word in (option.long_spelling, option.short_spelling)
            ),
            None,
        )


class BodyFileName(StrEnum):
    """
    The names :attr:`IssueCreationOption.BODY_FILE` gives a body that is no file.
    """

    STANDARD_INPUT = "-"
    """
    The body is read from standard input.
    """


# %% a body written as a here-document


class HereDocumentGroup(StrEnum):
    """
    The parts of a here-document substitution read back from its match.
    """

    TAB_STRIPPING = "tab_stripping"
    """
    The hyphen asking bash to strip each line's leading tabs, empty when absent.
    """

    QUOTE = "quote"
    """
    The quote around the delimiter, empty when it is bare.
    """

    DELIMITER = "delimiter"
    """
    The word ending the here-document.
    """

    TEXT = "text"
    """
    The here-document's lines.
    """


class HereDocumentSubstitution:
    """
    The output of ``cat`` reading a here-document, which a session writes a body of
    several lines as: ``"$(cat <<'EOF' ... EOF)"``.
    """

    @classproperty
    def pattern(cls) -> re.Pattern[str]:
        """
        A whole value that is such a substitution.

        >>> value = "$(cat <<'EOF'\\nFirst line\\nEOF\\n)"
        >>> HereDocumentSubstitution.pattern.fullmatch(value)["text"]
        'First line'
        """
        blank = CharacterSet.any_of(Separator.SPACE_OR_TAB).zero_or_more()
        quote = CharacterSet.any_of(ShellQuote.SINGLE_QUOTE, ShellQuote.DOUBLE_QUOTE)
        return RegularExpression.sequence(
            "$(cat",
            blank,
            "<<",
            RegularExpression.literal("-")
            .optional()
            .captured_as(HereDocumentGroup.TAB_STRIPPING),
            blank,
            quote.optional().captured_as(HereDocumentGroup.QUOTE),
            CharacterClass.WORD_CHARACTER.one_or_more().captured_as(
                HereDocumentGroup.DELIMITER
            ),
            RegularExpression.backreference(HereDocumentGroup.QUOTE),
            blank,
            Separator.LINE_BREAK,
            Wildcard.ANY_CHARACTER.zero_or_more(shortest=True).captured_as(
                HereDocumentGroup.TEXT
            ),
            Separator.LINE_BREAK,
            blank,
            RegularExpression.backreference(HereDocumentGroup.DELIMITER),
            Anchor.LINE_END,
            Separator.WHITESPACE.zero_or_more(),
            ")",
        ).compiled()

    @classmethod
    def expanded(cls, value: str) -> str:
        """
        :param value: A value of a command line, as the shell's quoting leaves it.
        :return: The here-document's text when *value* is such a substitution, else
            *value* itself.
        """
        match = cls.pattern.fullmatch(value)
        if match is None:
            return value
        lines = match[HereDocumentGroup.TEXT].split("\n")
        if match[HereDocumentGroup.TAB_STRIPPING]:
            lines = [line.lstrip("\t") for line in lines]
        return "\n".join(lines)


# %% the command


@dataclass(frozen=True)
class IssueCreationCommand:
    """
    A command line opening an issue through GitHub's command line, with the options it
    gives the subcommand.
    """

    option_values: Mapping[IssueCreationOption, str]
    """
    The value given each option, the option's own word for one taking none.
    """

    @classmethod
    def from_command_line(cls, command: str) -> IssueCreationCommand | None:
        """
        :param command: A command line a session is about to run.
        :return: The issue creation it runs, ``None`` when it opens no issue.
        :raises ValueError: If its quotes are unbalanced.
        """
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        words = list(lexer)
        start = next(
            (
                position + 3
                for position in range(len(words) - 2)
                if words[position] == GitHubExecutable.COMMAND_LINE
                and words[position + 1] == IssueCommandWord.ISSUE
                and words[position + 2] in tuple(IssueCreationSubcommand)
            ),
            None,
        )
        if start is None:
            return None
        return cls(cls.read_options(words[start:]))

    @staticmethod
    def read_options(words: list[str]) -> dict[IssueCreationOption, str]:
        """
        :param words: The words after the subcommand, up to the end of the command line.
        :return: The value of each option given before a shell operator ends the command.
        """
        values: dict[IssueCreationOption, str] = {}
        remaining = iter(words)
        for word in remaining:
            is_shell_operator = bool(word) and set(word) <= set(ShellMetacharacter)
            if is_shell_operator:
                break
            spelling, separator, attached_value = word.partition("=")
            option = IssueCreationOption.spelled(spelling)
            if option is None:
                continue
            if not option.takes_value:
                values[option] = word
            elif separator:
                values[option] = attached_value
            else:
                values[option] = next(remaining, "")
        return values

    @property
    def opens_browser(self) -> bool:
        """
        Whether the issue is written in the browser instead of on the command line.
        """
        return IssueCreationOption.BROWSER in self.option_values

    @property
    def repository(self) -> Repository | None:
        """
        The repository the issue is opened in, ``None`` when the command names none.

        :raises basstler.github.repository.MalformedRepositoryError: If the name given
            names no repository.
        """
        reference = self.option_values.get(IssueCreationOption.REPOSITORY)
        if reference is None:
            return None
        return Repository.from_command_line_reference(reference)

    @property
    def issue_type(self) -> str | None:
        """
        The type the issue is opened with, ``None`` when none is given.
        """
        return self.option_values.get(IssueCreationOption.ISSUE_TYPE)

    def body(self, working_directory: Path) -> str | None:
        """
        :param working_directory: The directory the command runs in.
        :return: The issue's body, ``None`` when the command line does not hold it or
            name the file holding it.
        """
        if IssueCreationOption.BODY in self.option_values:
            return HereDocumentSubstitution.expanded(
                self.option_values[IssueCreationOption.BODY]
            )
        body_file = self.option_values.get(IssueCreationOption.BODY_FILE)
        if body_file is None or body_file == BodyFileName.STANDARD_INPUT:
            return None
        return TextFile(working_directory / body_file).read()
