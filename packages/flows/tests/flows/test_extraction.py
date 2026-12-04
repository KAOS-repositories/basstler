"""
Tests that extracting a flow example writes the flow file a review shows, the same every
time.
"""

from __future__ import annotations

import pytest
import yaml

from basstler.flows.extraction import FlowExtraction
from basstler.flows.flow_file import FlowFile
from basstler.flows.tracing import FlowTracing
from basstler.text_file import TextFile
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import ToyShopExample

# %% helpers


def extraction_of(example: ToyShopExample, output_directory) -> FlowExtraction:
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
    define, as the same flow file.
    """
    report = extraction_of(ToyShopExample.THREE_ARTICLES_BOUGHT, tmp_path).extract()

    read = FlowFile.from_json(yaml.safe_load(TextFile(report.path).read()))

    assert read == report.flow_file
