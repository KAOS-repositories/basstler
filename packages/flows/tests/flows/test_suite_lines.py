"""
Tests that the lines a project's whole test suite runs are recorded by the pytest
plugin.
"""

from __future__ import annotations

from pathlib import Path

from basstler.flows.source_definitions import SourceDefinitions
from basstler.flows.suite_lines import SuiteRun
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet

# %% the suite's lines


def test_the_lines_any_test_of_the_suite_ran_are_recorded(
    incomplete_kiosk: Path, tmp_path: Path
):
    """
    The only test sells an adult's ticket, so the child's price is the one line of the
    tariff no test ran.
    """
    suite = SuiteRun(
        test_paths=(FlowsSnippet.KIOSK_TESTS,),
        source_roots=(FlowsSnippet.KIOSK_SOURCES,),
    )
    selling = incomplete_kiosk / FlowsSnippet.KIOSK_SELLING
    definitions = SourceDefinitions(PythonSourceFile(selling))
    price = definitions.by_qualified_name["Tariff.price"]
    after_docstring = price.body[1]
    statements = {
        definitions.line(line): line
        for line in range(after_docstring.lineno, price.end_lineno + 1)
    }

    ran = suite.lines(tmp_path / "lines").lines_of(selling)

    assert {source: line in ran for source, line in statements.items()} == {
        "if age < 12:": True,
        "return 5": False,
        "return 10": True,
    }
