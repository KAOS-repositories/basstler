"""
The comments of a Python source, told apart by who reads them.
"""

from __future__ import annotations

import io
import re
import tokenize
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from basstler.class_property import classproperty
from basstler.regular_expression import Anchor, RegularExpression, Separator

# %% what a comment opens with


class CommentMarker(StrEnum):
    """
    The text a comment, or a kind of comment, opens with.
    """

    COMMENT = "#"
    """
    Opens every comment.
    """

    SECTION_HEADER = "# %%"
    """
    Opens a comment naming the section of the file below it.
    """


class ToolDirective(StrEnum):
    """
    What a comment addressed to a tool starts with, after its comment marker.
    """

    LINT_SUPPRESSION = "noqa"
    """
    Silences a linter finding on its line.
    """

    TYPE_COMMENT = "type:"
    """
    Gives a type checker a type or silences it.
    """

    PRAGMA = "pragma"
    """
    Instructs a coverage or other tool.
    """

    FORMATTER = "fmt:"
    """
    Switches the formatter off or on.
    """

    RUFF = "ruff:"
    """
    Configures ruff for the file.
    """

    INTERPRETER = "!"
    """
    Names the interpreter, in a script's first line.
    """

    ENCODING = "-*-"
    """
    Declares the file's encoding.
    """


class CommentKind(StrEnum):
    """
    Who a comment is written for.
    """

    PROSE = "prose"
    """
    A reader.
    """

    TOOL_DIRECTIVE = "tool directive"
    """
    A tool, such as a linter or a formatter.
    """

    SECTION_HEADER = "section header"
    """
    A reader finding their way between the file's sections.
    """


# %% the comments of a source


@dataclass(frozen=True)
class SourceComment:
    """
    One comment of a source: a comment ending code, or consecutive lines of comment
    standing on their own, which are one comment when they are prose.
    """

    first_line: int
    """
    Its first line, counting from one.
    """

    last_line: int
    """
    Its last line, counting from one.
    """

    text: str
    """
    Its words without the comment markers, its lines joined by spaces.
    """

    kind: CommentKind
    """
    Who it is written for.
    """

    ends_code: bool
    """
    Whether it follows code on its line rather than standing on lines of its own.
    """

    @classproperty
    def tool_directive(cls) -> re.Pattern[str]:
        """
        A comment addressed to a tool rather than a reader.

        >>> pattern = SourceComment.tool_directive
        >>> comments = ("# noqa: E501", "# the noqa rule")
        >>> [bool(pattern.match(comment)) for comment in comments]
        [True, False]
        """
        return RegularExpression.sequence(
            Anchor.LINE_START,
            CommentMarker.COMMENT,
            Separator.WHITESPACE.zero_or_more(),
            RegularExpression.either(*ToolDirective),
        ).compiled()

    @classmethod
    def read_all(cls, source: str) -> list[Self]:
        """
        :param source: A Python module's source.
        :return: Its comments, in order.
        """
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
        code_lines = {
            line
            for token in tokens
            if token.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE)
            for line in range(token.start[0], token.end[0] + 1)
        }
        comments: list[Self] = []
        for token in tokens:
            if token.type != tokenize.COMMENT:
                continue
            line = token.start[0]
            comment = cls(
                first_line=line,
                last_line=line,
                text=token.string.removeprefix(CommentMarker.COMMENT).strip(),
                kind=cls.kind_of(token.string),
                ends_code=line in code_lines,
            )
            previous = comments[-1] if comments else None
            if previous is not None and previous.continues_into(comment):
                comments[-1] = cls(
                    first_line=previous.first_line,
                    last_line=line,
                    text=f"{previous.text} {comment.text}",
                    kind=CommentKind.PROSE,
                    ends_code=False,
                )
                continue
            comments.append(comment)
        return comments

    @classmethod
    def kind_of(cls, comment: str) -> CommentKind:
        """
        :param comment: One comment's text, its marker included.
        :return: Who it is written for.
        """
        if comment.startswith(CommentMarker.SECTION_HEADER):
            return CommentKind.SECTION_HEADER
        if cls.tool_directive.match(comment):
            return CommentKind.TOOL_DIRECTIVE
        return CommentKind.PROSE

    def continues_into(self, comment: SourceComment) -> bool:
        """
        :return: Whether *comment*, on the line below this one, continues its prose.
        """
        return (
            self.kind is CommentKind.PROSE
            and comment.kind is CommentKind.PROSE
            and not self.ends_code
            and not comment.ends_code
            and comment.first_line == self.last_line + 1
        )
