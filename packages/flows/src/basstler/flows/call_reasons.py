"""
The reasons a source file gives for its calls, and the plain actions it describes, both
written as comments.
"""

from __future__ import annotations

import ast
import io
import tokenize
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

COMMENT_MARKER = "#"
"""
What opens a comment.
"""

# %% comments that are not prose


class ToolComment(StrEnum):
    """
    The openings of comments written for a tool rather than a reader, which are never
    actions.
    """

    NO_QUALITY_ASSURANCE = "noqa"
    """
    A linter's exemption.
    """

    TYPE = "type:"
    """
    A type checker's annotation.
    """

    PRAGMA = "pragma"
    """
    A coverage tool's instruction.
    """

    FORMATTER = "fmt:"
    """
    A formatter's instruction.
    """

    SECTION = "%%"
    """
    A section header.
    """

    RUFF = "ruff:"
    """
    A file-wide instruction to the linter.
    """

    SHEBANG = "!"
    """
    The interpreter a script runs with.
    """


class ReasonOpening(StrEnum):
    """
    The word that opens a comment giving the reason for a call, in any case.
    """

    TO = "to "
    """
    Opens the purpose the call serves.
    """


# %% reasons and actions


@dataclass(frozen=True)
class SourceAction:
    """
    A plain action a function takes that is not a call, as the comment above the
    statement taking it says.
    """

    line: int
    """
    The first line of the statement the comment is above.
    """

    text: str
    """
    The action, such as *checks the total is more than nothing*.
    """


@dataclass(frozen=True)
class CallReasons:
    """
    The reasons one source file gives for its calls, by the lines of the statements
    making them, and the actions its comments describe.

    A comment opening with *to* gives the reason for the calls of the statement it ends
    or stands above; any other comment standing above a statement is an action.
    """

    reasons: dict[int, str]
    """
    The reason given for the calls on each line it covers.
    """

    actions: tuple[SourceAction, ...]
    """
    The actions, in the order of their lines.
    """

    @classmethod
    def from_source(cls, text: str) -> Self:
        """
        :param text: A Python module's source.
        """
        spans = StatementSpans.from_tree(ast.parse(text))
        reasons: dict[int, str] = {}
        actions: list[SourceAction] = []
        for comment in SourceComment.every_in(text):
            span = (
                spans.covering(comment.line)
                if comment.ends_code
                else spans.first_after(comment.line)
            )
            if span is None or comment.is_for_a_tool:
                continue
            if comment.gives_a_reason:
                reasons.update(dict.fromkeys(span, comment.text))
                continue
            if not comment.ends_code:
                actions.append(SourceAction(line=span.start, text=comment.text))
        return cls(reasons=reasons, actions=tuple(actions))


# %% the comments and statements of a source


@dataclass(frozen=True)
class SourceComment:
    """
    One comment of a source, its consecutive lines joined when it stands alone and is
    not written for a tool.
    """

    line: int
    """
    Its last line.
    """

    text: str
    """
    Its text, without the comment markers.
    """

    ends_code: bool
    """
    Whether it follows code on its line rather than standing on lines of its own.
    """

    @classmethod
    def every_in(cls, text: str) -> list[Self]:
        """
        :param text: A Python module's source.
        :return: Its comments, in order.
        """
        comments: list[Self] = []
        code_lines: set[int] = set()
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        for token in tokens:
            if token.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE):
                code_lines.update(range(token.start[0], token.end[0] + 1))
        for token in tokens:
            if token.type != tokenize.COMMENT:
                continue
            line = token.start[0]
            words = token.string.removeprefix(COMMENT_MARKER).strip()
            ends_code = line in code_lines
            previous = comments[-1] if comments else None
            if (
                previous is not None
                and not ends_code
                and not previous.ends_code
                and previous.line == line - 1
                and not previous.is_for_a_tool
                and not words.startswith(tuple(ToolComment))
            ):
                comments[-1] = cls(
                    line=line, text=f"{previous.text} {words}", ends_code=False
                )
                continue
            comments.append(cls(line=line, text=words, ends_code=ends_code))
        return comments

    @property
    def gives_a_reason(self) -> bool:
        """
        Whether it gives the reason for a call.
        """
        return self.text.lower().startswith(tuple(ReasonOpening))

    @property
    def is_for_a_tool(self) -> bool:
        """
        Whether it is written for a tool rather than a reader.
        """
        return self.text.startswith(tuple(ToolComment))


@dataclass(frozen=True)
class StatementSpans:
    """
    The lines of each simple statement of a module, and of each compound statement's
    header.
    """

    spans: tuple[range, ...]
    """
    Each span's lines, ordered by their first line.
    """

    @classmethod
    def from_tree(cls, tree: ast.Module) -> Self:
        """
        :param tree: A module's syntax tree.
        """
        spans: list[range] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.stmt):
                continue
            body = [
                child
                for child in ast.iter_child_nodes(node)
                if isinstance(child, ast.stmt)
            ]
            last = body[0].lineno - 1 if body else node.end_lineno or node.lineno
            spans.append(range(node.lineno, max(last, node.lineno) + 1))
        return cls(spans=tuple(sorted(spans, key=lambda span: span.start)))

    def covering(self, line: int) -> range | None:
        """
        :return: The innermost span holding *line*, or ``None``.
        """
        holding = [span for span in self.spans if line in span]
        return min(holding, key=len) if holding else None

    def first_after(self, line: int) -> range | None:
        """
        :return: The first span starting after *line*, or ``None``.
        """
        return next((span for span in self.spans if span.start > line), None)
