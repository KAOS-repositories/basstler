"""
The reasons a source file gives for its calls, and the plain actions it describes, both
written as comments.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from basstler.flows.source_definitions import SourceDefinitions
from basstler.source_comments import CommentKind, SourceComment

# %% comments giving reasons


class ReasonOpening(StrEnum):
    """
    The word that opens a comment giving the reason for a call, in any case.
    """

    TO = "to "
    """
    Opens the purpose the call serves.
    """


class CallDecision(StrEnum):
    """
    Whether a call is part of the story a flow tells, as the comment covering its line
    decides; a comment marking a detail is spelled as :attr:`DETAIL`'s value.
    """

    STORY = "story"
    """
    A comment opening with :attr:`ReasonOpening.TO` gives the call's reason.
    """

    DETAIL = "detail"
    """
    The call is a detail of how its caller works.
    """

    UNDECIDED = "undecided"
    """
    No comment decides the call.
    """


# %% reasons and actions


@dataclass(frozen=True)
class CallReasons:
    """
    The decisions one source file's comments make on its calls, by the lines they
    cover, and the actions its comments describe.

    A comment opening with *to* or reading *detail* decides the calls of the statement
    whose last line it ends or which it stands above, of the one other line it ends, or
    of the line below it inside a statement; any other comment standing above a
    statement is an action.
    """

    story_reasons: dict[int, str]
    """
    The reason given for the calls on each line it covers, which makes them part of
    the story.
    """

    detail_lines: frozenset[int]
    """
    The lines whose calls are marked as details.
    """

    actions: dict[int, str]
    """
    Each action a comment describes, such as *checks the total is more than nothing*,
    by the first line of the statement below it, in the order of their lines.
    """

    @classmethod
    def from_source(cls, definitions: SourceDefinitions) -> Self:
        """
        :param definitions: The definitions of the source file read.
        """
        spans = StatementSpans.from_tree(definitions.tree)
        statement_wide: dict[int, str] = {}
        one_line: dict[int, str] = {}
        actions: dict[int, str] = {}
        for comment in SourceComment.read_all(definitions.text):
            if comment.kind is not CommentKind.PROSE:
                continue
            decides = cls.decides(comment.text)
            holding = spans.covering(comment.last_line)
            if holding is not None and decides:
                ends_statement = comment.ends_code and comment.last_line == holding[-1]
                if ends_statement:
                    statement_wide.update(dict.fromkeys(holding, comment.text))
                    continue
                line = comment.last_line + (0 if comment.ends_code else 1)
                one_line[line] = comment.text
                continue
            if holding is not None or comment.ends_code:
                continue
            below = spans.first_after(comment.last_line)
            if below is None:
                continue
            if decides:
                statement_wide.update(dict.fromkeys(below, comment.text))
                continue
            actions[below.start] = comment.text
        decided = statement_wide | one_line
        return cls(
            story_reasons={
                line: text
                for line, text in decided.items()
                if text.lower() != CallDecision.DETAIL
            },
            detail_lines=frozenset(
                line
                for line, text in decided.items()
                if text.lower() == CallDecision.DETAIL
            ),
            actions=actions,
        )

    @staticmethod
    def decides(text: str) -> bool:
        """
        :return: Whether a comment reading *text* decides calls rather than describing
            an action.
        """
        lowered = text.lower()
        return (
            lowered.startswith(tuple(ReasonOpening)) or lowered == CallDecision.DETAIL
        )

    def decision_on(self, line: int) -> CallDecision:
        """
        :return: The decision on the calls made on *line*.
        """
        if line in self.story_reasons:
            return CallDecision.STORY
        if line in self.detail_lines:
            return CallDecision.DETAIL
        return CallDecision.UNDECIDED


# %% the statements of a source


@dataclass(frozen=True)
class StatementSpans:
    """
    The lines of each simple statement of a module, and of each compound statement's
    header, which ends with the last expression it holds.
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
        spans = [
            cls.header_lines(node)
            for node in ast.walk(tree)
            if isinstance(node, ast.stmt)
        ]
        return cls(spans=tuple(sorted(spans, key=lambda span: span.start)))

    @staticmethod
    def lines_of(node: ast.expr | ast.stmt) -> range:
        """
        :return: The lines *node* spans.
        """
        return range(node.lineno, (node.end_lineno or node.lineno) + 1)

    @classmethod
    def header_lines(cls, statement: ast.stmt) -> range:
        """
        :return: The lines of a simple *statement*, or of a compound one's header.
        """
        return range(statement.lineno, cls.header_end(statement) + 1)

    @classmethod
    def header_end(cls, statement: ast.stmt) -> int:
        """
        :return: The last line of a simple *statement*, or of a compound one's header:
            the last line of the expressions it holds outside its body and decorators.
        """
        children = list(ast.iter_child_nodes(statement))
        if not any(isinstance(child, ast.stmt) for child in children):
            return cls.lines_of(statement).stop - 1
        decorators = (
            statement.decorator_list
            if isinstance(
                statement, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
            )
            else []
        )
        ends = [
            part.end_lineno
            for child in children
            if not isinstance(child, ast.stmt | ast.ExceptHandler | ast.match_case)
            and child not in decorators
            for part in ast.walk(child)
            if isinstance(part, ast.expr | ast.arg) and part.end_lineno is not None
        ]
        return max([statement.lineno, *ends])

    @classmethod
    def first_header(cls, statements: list[ast.stmt]) -> range:
        """
        :return: The lines of the first of *statements* that runs code, or of its header
            when it is compound; no lines when there is none.
        """
        running = [
            statement
            for statement in statements
            if not isinstance(statement, ast.Global | ast.Nonlocal)
            and not (isinstance(statement, ast.AnnAssign) and statement.value is None)
        ]
        if not running:
            return range(0)
        return cls.header_lines(running[0])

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
