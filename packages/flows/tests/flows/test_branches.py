"""
Tests that the branches of a function's decisions are read from its source.
"""

from __future__ import annotations

import pytest

from basstler.flows.branches import Branch, BranchKind
from basstler.flows.call_reasons import CallReasons
from basstler.flows.source_definitions import SourceDefinitions
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet

# %% branches


def test_every_way_of_deciding_is_a_branch_named_by_its_choice():
    """
    A loop's body, an ``except`` handler, each ``case``, each side of an ``if`` and its
    ``elif``, and what follows an ``if`` that returns are branches; an ``if`` is named
    by the comment above it, else by its test.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.BRANCHES))
    actions = CallReasons.from_source(definitions).actions
    body = definitions.by_qualified_name["decide"].body[1:]

    branches = [
        (branch.kind, branch.choice, definitions.line(branch.statements[0].lineno))
        for branch in Branch.all_in(body, actions)
    ]

    assert branches == [
        (BranchKind.LOOP_BODY, "for item in items", "log(item)"),
        (BranchKind.LOOP_BODY, "while mode > 3", "mode -= 1"),
        (BranchKind.HANDLER, "except OSError", 'log("missing")'),
        (BranchKind.CASE, "case 0", 'log("zero")'),
        (BranchKind.CASE, "case _", 'log("other")'),
        (BranchKind.TAKEN, "checks the mode is known", 'log("one")'),
        (BranchKind.TAKEN, "mode == 2", 'log("two")'),
        (BranchKind.OTHERWISE, "mode == 2", 'log("many")'),
        (BranchKind.TAKEN, "not items", "return None"),
        (BranchKind.OTHERWISE, "not items", "return log(items)"),
    ]


def test_the_other_side_of_an_if_that_returns_runs_its_else_then_what_follows():
    """
    When the body of an ``if`` with an ``else`` returns, what follows the ``if`` runs
    only on its other side.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.BRANCHES))
    body = definitions.by_qualified_name["settle"].body[1:]

    otherwise = next(
        branch
        for branch in Branch.all_in(body, {})
        if branch.kind is BranchKind.OTHERWISE
    )

    assert [
        definitions.line(statement.lineno) for statement in otherwise.statements
    ] == [
        "log.refund(paid)",
        "log.close()",
    ]


@pytest.mark.parametrize(
    ("function_name", "declaration_source"),
    [("count", "total: int"), ("tally.<locals>.count_one", "nonlocal total")],
)
def test_a_branch_opening_with_a_declaration_ran_when_its_next_statement_did(
    function_name: str, declaration_source: str
):
    """
    A declaration (``nonlocal``, or an annotation without a value) runs no code, so the
    statement after it tells whether the branch ran.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.BRANCHES))
    body = definitions.by_qualified_name[function_name].body[1:]
    taken = next(iter(Branch.all_in(body, {})))
    declaration, after_it = taken.statements[:2]

    ran = taken.has_run(frozenset({after_it.lineno}))

    assert (definitions.line(declaration.lineno), ran) == (declaration_source, True)


def test_a_branch_would_call_the_functions_it_names_in_source_order():
    """
    The functions a branch would call are listed in the order they are written, without
    Python's builtins.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.BRANCHES))
    statements = definitions.by_qualified_name["report"].body[1:]

    called = (definitions.line(statements[0].lineno), Branch.names_called(statements))

    assert called == (
        "log.opened(len(items)).write(sorted(items))",
        ("opened", "write"),
    )
