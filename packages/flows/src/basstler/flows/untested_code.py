"""
The branches of a flow's functions that no test runs, which a test has to take before
the flow is complete.
"""

from __future__ import annotations

import ast
import builtins
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from basstler.flows.call_reasons import StatementSpans
from basstler.flows.flow_view import CallSelection, KeptCall
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.suite_lines import SuiteLines
from basstler.flows.tracing import FlowTrace, TracedCall


class BranchKind(StrEnum):
    """
    Which side of which decision a branch is.
    """

    TAKEN = "yes"
    """
    The body of an ``if`` or ``elif``, run when its test holds.
    """

    OTHERWISE = "otherwise"
    """
    The ``else`` of an ``if``, or what follows an ``if`` whose body returns or raises.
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

    decision: str
    """
    What decides it: the comment above an ``if``, else its test, or the loop's,
    handler's or case's header.
    """

    statements: list[ast.stmt]
    """
    What runs on it.
    """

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
                decision = actions.get(statement.lineno) or ast.unparse(statement.test)
                yield cls(BranchKind.TAKEN, decision, statement.body)
                ends = isinstance(statement.body[-1], ast.Return | ast.Raise)
                is_elif = len(statement.orelse) == 1 and isinstance(
                    statement.orelse[0], ast.If
                )
                otherwise = statement.orelse or (
                    statements[index + 1 :] if ends else []
                )
                if otherwise and not is_elif:
                    yield cls(BranchKind.OTHERWISE, decision, otherwise)
                yield from cls.all_in(statement.body, actions)
                yield from cls.all_in(statement.orelse, actions)
                continue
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


@dataclass(frozen=True)
class UntestedBranch:
    """
    A branch of one of a flow's functions that no test runs.
    """

    function: str
    """
    The function's dotted name.
    """

    path: Path
    """
    The file defining it.
    """

    line: int
    """
    The first line of the branch's first statement.
    """

    source: str
    """
    That line's text.
    """

    kind: BranchKind
    """
    Which side of which decision the branch is.
    """

    decision: str
    """
    What decides it.
    """

    would_call: tuple[str, ...]
    """
    The functions it calls, by the names its source uses.
    """


# %% finding them


@dataclass(frozen=True)
class UntestedCode:
    """
    Finds the branches of a flow's functions that no test of the suite runs.
    """

    catalog: SourceCatalog
    """
    The sources the functions are read from.
    """

    suite_lines: SuiteLines
    """
    The lines the whole test suite ran.
    """

    def branches_of(self, trace: FlowTrace) -> tuple[UntestedBranch, ...]:
        """
        :return: The untested branches of the run, its steps and conditions, and every
            function the flow keeps below them, in the order the run reaches them.
        """
        untested: list[UntestedBranch] = []
        functions = {
            (call.path, call.qualified_name): call for call in self.kept(trace)
        }
        for call in functions.values():
            definitions = self.catalog.definitions_of(call.path)
            definition = definitions.by_qualified_name.get(call.qualified_name)
            if definition is None:
                continue
            actions = {
                action.line: action.text
                for action in self.catalog.reasons_of(call.path).actions
            }
            ran = self.suite_lines.lines_of(call.path) | frozenset(
                trace.ran_lines.get(call.path, ())
            )
            for branch in Branch.all_in(definition.body, actions):
                if branch.has_run(ran):
                    continue
                line = branch.statements[0].lineno
                untested.append(
                    UntestedBranch(
                        function=call.function,
                        path=call.path,
                        line=line,
                        source=definitions.line(line),
                        kind=branch.kind,
                        decision=branch.decision,
                        would_call=Branch.names_called(branch.statements),
                    )
                )
        return tuple(untested)

    def kept(self, trace: FlowTrace) -> Iterator[TracedCall]:
        """
        :return: The run, then each call it makes with the calls kept below it, those
            outside the project left out.
        """
        yield trace.run
        for call in trace.run.calls:
            yield from self.flattened(
                KeptCall(call=call, below=CallSelection(self.catalog).kept_below(call))
            )

    def flattened(self, kept: KeptCall) -> Iterator[TracedCall]:
        """
        :return: *kept*'s call and those kept below it, depth first.
        """
        if kept.call.outside_the_project:
            return
        yield kept.call
        for below in kept.below:
            yield from self.flattened(below)
