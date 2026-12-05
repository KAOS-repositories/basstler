"""
The branches of a function's decisions, as its source states them.
"""

from __future__ import annotations

import ast
import builtins
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

from basstler.flows.call_reasons import StatementSpans


class BranchKind(StrEnum):
    """
    Which side of which decision a branch is.
    """

    TAKEN = "yes"
    """
    The body of an ``if`` or ``elif``, run when its test holds.
    """

    NOT_TAKEN = "no"
    """
    The body of an ``if`` testing that one of the flow's conditions does not hold.
    """

    OTHERWISE = "otherwise"
    """
    The ``else`` of an ``if``, then what follows it when its body returns or raises.
    """

    LOOP_BODY = "loop body"
    """
    The body of a ``for`` or ``while`` loop, run when the loop is entered.
    """

    HANDLER = "except handler"
    """
    An ``except`` handler, run when its exception is raised.
    """

    CASE = "match case"
    """
    A ``case`` of a ``match``, run when its pattern matches.
    """


@dataclass(frozen=True)
class Branch:
    """
    One branch of a function's decisions, as its source states it.
    """

    kind: BranchKind
    """
    Which side of which decision it is.
    """

    choice: str
    """
    What chooses it: the comment above an ``if``, else its test, or the loop's,
    handler's or case's header.
    """

    statements: list[ast.stmt]
    """
    What runs on it.
    """

    @classmethod
    def sides_of(
        cls, statement: ast.If, following: list[ast.stmt], actions: dict[int, str]
    ) -> tuple[Branch, Branch]:
        """
        :param following: The statements after *statement* in its block.
        :param actions: The text of the comment above a statement, by its line.
        :return: The side run when the test holds, and the side run otherwise: the
            ``else``, then *following* when the first side returns or raises.
        """
        choice = actions.get(statement.lineno) or ast.unparse(statement.test)
        return cls(BranchKind.TAKEN, choice, statement.body), cls(
            BranchKind.OTHERWISE, choice, cls.otherwise_of(statement, following)
        )

    @classmethod
    def otherwise_of(
        cls, statement: ast.If, following: list[ast.stmt]
    ) -> list[ast.stmt]:
        """
        :param following: The statements after *statement* in its block.
        :return: What runs when the test of *statement* fails: its ``else``, then
            *following* when its body returns or raises.
        """
        return statement.orelse + (following if cls.leaves(statement.body) else [])

    @staticmethod
    def leaves(statements: list[ast.stmt]) -> bool:
        """
        :return: Whether *statements* end by returning or raising, so nothing after
            their block runs.
        """
        return bool(statements) and isinstance(statements[-1], ast.Return | ast.Raise)

    @classmethod
    def all_in(
        cls, statements: list[ast.stmt], actions: dict[int, str]
    ) -> Iterator[Branch]:
        """
        :param actions: The text of the comment above a statement, by its line.
        :return: The branches of *statements* and of everything they hold, in source
            order.
        """
        for index, statement in enumerate(statements):
            if isinstance(statement, ast.If):
                taken, otherwise = cls.sides_of(
                    statement, statements[index + 1 :], actions
                )
                yield taken
                is_elif = len(statement.orelse) == 1 and isinstance(
                    statement.orelse[0], ast.If
                )
                if otherwise.statements and not is_elif:
                    yield otherwise
            if isinstance(statement, ast.For | ast.AsyncFor | ast.While):
                header = ast.unparse(statement).splitlines()[0].removesuffix(":")
                yield cls(BranchKind.LOOP_BODY, header, statement.body)
            if isinstance(statement, ast.Try | ast.TryStar):
                for handler in statement.handlers:
                    caught = "" if handler.type is None else ast.unparse(handler.type)
                    yield cls(BranchKind.HANDLER, f"except {caught}", handler.body)
            if isinstance(statement, ast.Match):
                for case in statement.cases:
                    yield cls(
                        BranchKind.CASE, f"case {ast.unparse(case.pattern)}", case.body
                    )
            for block in cls.inner_blocks(statement):
                yield from cls.all_in(block, actions)

    @staticmethod
    def inner_blocks(statement: ast.stmt) -> list[list[ast.stmt]]:
        """
        :return: The blocks of statements *statement* holds, in source order.
        """
        if isinstance(statement, ast.Try | ast.TryStar):
            return [
                statement.body,
                *(handler.body for handler in statement.handlers),
                statement.orelse,
                statement.finalbody,
            ]
        if isinstance(statement, ast.Match):
            return [case.body for case in statement.cases]
        if isinstance(statement, ast.For | ast.AsyncFor | ast.While | ast.If):
            return [statement.body, statement.orelse]
        if isinstance(statement, ast.With | ast.AsyncWith):
            return [statement.body]
        return []

    @staticmethod
    def names_called(statements: list[ast.stmt]) -> tuple[str, ...]:
        """
        :return: The names of the functions *statements* call, each once, in the order
            they are written, without Python's builtins.
        """
        called = sorted(
            (
                node.func
                for statement in statements
                for node in ast.walk(statement)
                if isinstance(node, ast.Call)
            ),
            key=lambda function: (function.end_lineno, function.end_col_offset),
        )
        names = [
            function.attr if isinstance(function, ast.Attribute) else function.id
            for function in called
            if isinstance(function, ast.Attribute)
            or (isinstance(function, ast.Name) and function.id not in vars(builtins))
        ]
        return tuple(dict.fromkeys(names))

    def has_run(self, ran_lines: frozenset[int]) -> bool:
        """
        :return: Whether any of *ran_lines* is a line of the branch's first statement.
        """
        return not ran_lines.isdisjoint(StatementSpans.first_header(self.statements))
