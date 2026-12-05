"""
Tests that the branches of a flow's functions no test runs are found.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.flows.call_reasons import CallReasons
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.source_definitions import SourceDefinitions
from basstler.flows.suite_lines import SuiteRun
from basstler.flows.tracing import FlowTracing
from basstler.flows.untested_code import Branch, BranchKind, UntestedCode
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import KioskExample

# %% helpers


def untested_branches_of_the_kiosk(output: Path) -> list[tuple[object, ...]]:
    """
    :return: Each untested branch of the kiosk in the working directory, as its
        function, the source of its first line, its side, its decision and what it
        would call.
    """
    trace = FlowTracing(
        example=KioskExample.ADULT_TICKET_SOLD,
        source_roots=(FlowsSnippet.KIOSK_SOURCES,),
    ).trace()
    suite_lines = SuiteRun(
        test_paths=(FlowsSnippet.KIOSK_TESTS,),
        source_roots=(FlowsSnippet.KIOSK_SOURCES,),
    ).lines(output)
    found = UntestedCode(catalog=SourceCatalog(), suite_lines=suite_lines)
    return [
        (
            branch.function,
            branch.source,
            branch.kind,
            branch.decision,
            branch.would_call,
        )
        for branch in found.branches_of(trace)
    ]


# %% branches


def test_every_way_of_deciding_is_a_branch_named_by_its_decision():
    """
    A loop's body, an ``except`` handler, each ``case``, each side of an ``if`` and its
    ``elif``, and what follows an ``if`` that returns are branches; an ``if`` is named
    by the comment above it, else by its test.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.BRANCHES))
    actions = {
        action.line: action.text
        for action in CallReasons.from_source(definitions).actions
    }
    body = definitions.by_qualified_name["decide"].body[1:]

    branches = [
        (branch.kind, branch.decision, definitions.line(branch.statements[0].lineno))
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


# %% untested branches


def test_a_branch_of_a_kept_function_no_test_runs_is_untested(
    incomplete_kiosk: Path, tmp_path: Path
):
    """
    Only an adult's ticket is tested, so the tariff's price for a child is untested.
    """
    assert untested_branches_of_the_kiosk(tmp_path / "lines") == [
        ("kiosk.selling.Tariff.price", "return 5", BranchKind.TAKEN, "age < 12", ())
    ]


def test_a_flow_whose_branches_all_run_in_some_test_has_none_untested(
    complete_kiosk: Path, tmp_path: Path
):
    """
    A test selling a child's ticket runs the branch the flow's example does not.
    """
    assert untested_branches_of_the_kiosk(tmp_path / "lines") == []
