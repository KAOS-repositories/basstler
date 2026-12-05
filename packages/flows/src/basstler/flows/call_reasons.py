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
    def from_source(cls, definitions: SourceDefinitions) -> Self:
        """
        :param definitions: The definitions of the source file read.
        """
        spans = StatementSpans.from_tree(definitions.tree)
        reasons: dict[int, str] = {}
        actions: list[SourceAction] = []
        for comment in SourceComment.read_all(definitions.text):
            span = (
                spans.covering(comment.last_line)
                if comment.ends_code
                else spans.first_after(comment.last_line)
            )
            if span is None or comment.kind is not CommentKind.PROSE:
                continue
            if comment.text.lower().startswith(tuple(ReasonOpening)):
                reasons.update(dict.fromkeys(span, comment.text))
                continue
            if not comment.ends_code:
                actions.append(SourceAction(line=span.start, text=comment.text))
        return cls(reasons=reasons, actions=tuple(actions))


# %% the statements of a source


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
