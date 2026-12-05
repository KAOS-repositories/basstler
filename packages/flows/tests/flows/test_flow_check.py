"""
Tests that checking a project's flows lists what they still lack, and nothing once they
are complete.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.flows.command_line import FlowsExitCode, check
from basstler.flows.flow_check import FindingKind, FlowCheck, FlowExampleFinder
from basstler_testing.constants.paths import FlowsSnippet

# %% helpers


def kiosk_findings(output: Path) -> list[tuple[FindingKind, str]]:
    """
    :return: What the kiosk in the working directory lacks, as each finding's kind and
        the source line it is missing on.
    """
    flow_check = FlowCheck(
        test_paths=(FlowsSnippet.KIOSK_TESTS,),
        source_roots=(FlowsSnippet.KIOSK_SOURCES,),
    )
    findings = flow_check.findings(flow_check.suite_lines(output))
    return [(finding.kind, finding.source) for finding in findings]


# %% the examples


def test_the_examples_are_the_classes_deriving_from_flow_example_none_extends():
    """
    Two examples sharing a base example are found, the base and a class that is no
    example are not.
    """
    directory = FlowsSnippet.DERIVED_EXAMPLES.parent
    module = FlowsSnippet.DERIVED_EXAMPLES.stem

    examples = FlowExampleFinder((FlowsSnippet.DERIVED_EXAMPLES,)).examples(directory)

    assert examples == (f"{module}:ChildTicketSold", f"{module}:AdultTicketSold")


def test_classes_of_the_same_name_in_other_files_do_not_hide_an_example():
    """
    Each class's bases are read in its own file first, so a report's classes named like
    an example and its base elsewhere neither hide that example nor become one.
    """
    directory = FlowsSnippet.REPEATED_EXAMPLE_NAMES

    examples = FlowExampleFinder((directory,)).examples(directory)

    assert examples == ("first:Sold",)


# %% the findings


def test_an_incomplete_flow_lists_its_undecided_call_undescribed_if_and_untested_branch(
    incomplete_kiosk: Path, tmp_path: Path
):
    """
    The tariff is called without a reason, its ``if`` has no comment, and no test sells
    a child's ticket.
    """
    assert kiosk_findings(tmp_path / "lines") == [
        (FindingKind.UNDECIDED_CALL, "return Tariff().price(age)"),
        (FindingKind.UNDESCRIBED_DECISION, "if age < 12:"),
        (FindingKind.UNTESTED_BRANCH, "return 5"),
    ]


def test_a_complete_flow_lists_nothing(complete_kiosk: Path, tmp_path: Path):
    """
    With the call decided, the ``if`` described and a child's ticket tested, nothing is
    left.
    """
    assert kiosk_findings(tmp_path / "lines") == []


# %% the command


def test_the_command_fails_until_the_flow_is_complete(incomplete_kiosk: Path):
    """
    The check exits with the status saying a flow is incomplete.
    """
    status = check(
        source_root=(FlowsSnippet.KIOSK_SOURCES,), test_path=(FlowsSnippet.KIOSK_TESTS,)
    )

    assert status is FlowsExitCode.FLOW_INCOMPLETE


def test_the_command_passes_once_the_flow_is_complete(complete_kiosk: Path):
    """
    The check exits successfully once nothing is left.
    """
    status = check(
        source_root=(FlowsSnippet.KIOSK_SOURCES,), test_path=(FlowsSnippet.KIOSK_TESTS,)
    )

    assert status is FlowsExitCode.SUCCESS


def test_a_project_without_flow_examples_passes_without_running_its_suite(
    monkeypatch: pytest.MonkeyPatch,
):
    """
    With no flow example to check, the suite is not run, so tests pytest cannot even
    collect do not fail the check.
    """
    monkeypatch.chdir(FlowsSnippet.WITHOUT_FLOW_EXAMPLES)

    status = check(source_root=(Path("src"),), test_path=(Path("tests"),))

    assert status is FlowsExitCode.SUCCESS
