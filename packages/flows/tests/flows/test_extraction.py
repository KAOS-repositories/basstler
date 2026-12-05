"""
Tests that extracting a flow example writes the flow file a review shows, the same every
time.
"""

from __future__ import annotations

import logging
import pkgutil
from pathlib import Path

import pytest
import yaml

from basstler.flows.command_line import extract
from basstler.flows.construct import Flow
from basstler.flows.extraction import FlowExtraction
from basstler.flows.flow_file import FlowFile, FlowFileCall
from basstler.flows.flow_view import FlowView
from basstler.flows.suite_lines import SuiteRun
from basstler.flows.untested_code import BranchKind
from basstler.flows.tracing import FlowTracing
from basstler.locations import FileSuffix
from basstler.text_file import TextFile
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import (
    KioskExample,
    ParcelExample,
    ToyShopExample,
)

# %% helpers


def extraction_of(example: ToyShopExample, output_directory: Path) -> FlowExtraction:
    """
    :return: The extraction of the toy shop's *example* into *output_directory*.
    """
    return FlowExtraction(
        tracing=FlowTracing(
            example=example, source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,)
        ),
        output_directory=output_directory,
    )


# %% the file written


@pytest.mark.parametrize(
    "example", [ToyShopExample.THREE_ARTICLES_BOUGHT, ToyShopExample.EMPTY_BASKET]
)
def test_the_flow_file_written_is_the_one_kept_for_the_example(example, tmp_path):
    """
    The file extracted from each example equals the one kept beside the toy shop: the
    sky view from the flow's source, the calls below from the run, the branch that did
    not run from the source.
    """
    report = extraction_of(example, tmp_path).extract()

    expected = (
        FlowsSnippet.EXPECTED_FLOW_FILES / example.name.lower() / report.path.name
    )
    assert TextFile(report.path).read() == TextFile(expected).read()


def test_extracting_twice_writes_the_same_bytes(tmp_path):
    """
    A second extraction of one example writes a file byte for byte the same.
    """
    first = extraction_of(ToyShopExample.THREE_ARTICLES_BOUGHT, tmp_path / "first")
    second = extraction_of(ToyShopExample.THREE_ARTICLES_BOUGHT, tmp_path / "second")

    assert first.extract().path.read_bytes() == second.extract().path.read_bytes()


def test_the_file_written_reads_back_as_the_flow_it_holds(tmp_path):
    """
    The written file parses into the flow file format, which refuses any key it does not
    define, and writes back as the same text.
    """
    report = extraction_of(ToyShopExample.THREE_ARTICLES_BOUGHT, tmp_path).extract()
    text = TextFile(report.path).read()

    read = FlowFile.from_json(yaml.safe_load(text))

    flow_class = report.trace.run.function.removesuffix(f".{Flow.run.__name__}")
    assert read.yaml_text(flow_class) == text


# %% the command


def test_extracting_a_run_calling_more_than_its_steps_warns_of_the_statement(
    tmp_path, caplog
):
    """
    The command writes the flow file and warns of the run's statement calling a function
    that is no step.
    """
    extract(
        ParcelExample.PARCEL_POSTED,
        source_root=(FlowsSnippet.TOY_SHOP_SOURCES,),
        output=tmp_path,
    )

    warnings = [
        record.getMessage().rpartition(": ")[2]
        for record in caplog.records
        if record.levelno == logging.WARNING
    ]
    assert warnings == ["label = parcel.upper()"]


def test_the_command_writes_the_view_asked_for(tmp_path, toy_shop_importable):
    """
    Asked for the details, the command shows the call its caller marks as a detail,
    which the reasoned view leaves out.
    """
    reorder = pkgutil.resolve_name("toy_shop.reordering:ReorderStock")

    extract(
        ToyShopExample.APPLES_REORDERED,
        source_root=(FlowsSnippet.TOY_SHOP_SOURCES,),
        output=tmp_path,
        view=FlowView.DETAILS,
    )

    (written,) = tmp_path.glob(f"*{FileSuffix.YAML}")
    flow_file = FlowFile.from_json(yaml.safe_load(TextFile(written).read()))
    step = next(item for item in flow_file.entry.do if isinstance(item, FlowFileCall))
    assert [item.call for item in step.do if isinstance(item, FlowFileCall)] == [
        f"{reorder.__module__}.{reorder.planned.__qualname__}"
    ]


def test_given_the_suite_s_lines_the_file_lists_the_branches_no_test_runs(
    incomplete_kiosk: Path, tmp_path: Path
):
    """
    The kiosk's flow file lists the tariff's price for a child, which no test runs.
    """
    suite_lines = SuiteRun(
        test_paths=(FlowsSnippet.KIOSK_TESTS,),
        source_roots=(FlowsSnippet.KIOSK_SOURCES,),
    ).lines(tmp_path / "lines")
    extraction = FlowExtraction(
        tracing=FlowTracing(
            example=KioskExample.ADULT_TICKET_SOLD,
            source_roots=(FlowsSnippet.KIOSK_SOURCES,),
        ),
        output_directory=tmp_path / "flows",
        suite_lines=suite_lines,
    )

    report = extraction.extract()

    flow_file = FlowFile.from_json(yaml.safe_load(TextFile(report.path).read()))
    assert [
        (branch.source, branch.side, branch.decision)
        for branch in flow_file.untested_branches
    ] == [("return 5", BranchKind.TAKEN, "age < 12")]
