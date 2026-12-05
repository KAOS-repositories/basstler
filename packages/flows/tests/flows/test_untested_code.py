"""
Tests that the branches of a flow's functions no test runs are found.
"""

from __future__ import annotations

from pathlib import Path

from basstler.flows.branches import BranchKind
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.suite_lines import SuiteRun
from basstler.flows.tracing import FlowTracing
from basstler.flows.untested_code import UntestedCode
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import KioskExample

# %% helpers


def untested_branches_of_the_kiosk(output: Path) -> list[tuple[object, ...]]:
    """
    :return: Each untested branch of the kiosk in the working directory, as its
        function, the source of its first line, its kind, its choice and what it would
        call.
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
            branch.choice,
            branch.would_call,
        )
        for branch in found.branches_of(trace)
    ]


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
