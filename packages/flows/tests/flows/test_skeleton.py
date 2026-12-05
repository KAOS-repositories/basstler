"""
Tests that a flow's skeleton is read from its source alone.
"""

from __future__ import annotations

import sys

import pytest

from basstler.flows.docstring import Docstring
from basstler.flows.exceptions import FlowSourceIncomplete
from basstler.flows.flow_parts import FlowPart
from basstler.flows.skeleton import FlowMethod, FlowSkeleton
from basstler.flows.source_definitions import SourceDefinitions
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet

# %% the sky view


@pytest.fixture
def place_order() -> FlowSkeleton:
    """
    The toy shop's ordering flow, read from its source.
    """
    return FlowSkeleton.from_source(
        SourceDefinitions(PythonSourceFile(FlowsSnippet.ORDERING)), "PlaceOrder"
    )


def test_the_title_and_description_come_from_the_flow_class_docstring(place_order):
    """
    The docstring's summary is the flow's title, and the paragraphs after it are its
    description.
    """
    assert (place_order.docstring.summary_phrase, place_order.docstring.paragraphs) == (
        "Place a customer's order",
        (
            "The basket is priced, nothing more happens when it is empty, and "
            "otherwise the payment is taken and the receipt sent.",
        ),
    )


def test_the_input_and_output_come_from_the_run_docstring(place_order):
    """
    The run's ``:param:`` of its input describes what the flow takes, and its
    ``:return:`` what it gives.
    """
    assert (
        place_order.input_description,
        place_order.run_docstring.return_description,
    ) == ("A customer's basket of articles", "The receipt sent to the customer")


def test_the_steps_come_in_the_order_the_run_calls_them(place_order):
    """
    The methods marked as steps are listed in the order the run first calls them.
    """
    assert [step.method_name for step in place_order.steps] == [
        "price_the_basket",
        "take_the_payment",
        "send_the_receipt",
    ]


def test_the_conditions_are_the_methods_marked_as_conditions(place_order):
    """
    The one method marked as a condition is the flow's one condition.
    """
    assert [condition.method_name for condition in place_order.conditions] == [
        "basket_is_empty"
    ]


def test_reading_a_flow_does_not_import_its_module():
    """
    Reading the skeleton leaves the flow's module unimported.
    """
    imported = set(sys.modules)

    FlowSkeleton.from_source(
        SourceDefinitions(PythonSourceFile(FlowsSnippet.ORDERING)), "PlaceOrder"
    )

    assert set(sys.modules) - imported == set()


def test_a_step_is_titled_by_its_method_name_and_summarised_by_its_docstring(
    place_order,
):
    """
    A step's title is its method's name in words, its summary the docstring's first
    paragraph and its details the rest.
    """
    payment = place_order.step_named("take_the_payment")

    assert payment is not None
    assert (payment.identifier, payment.title) == (
        "take-the-payment",
        "Take the payment",
    )
    assert payment.docstring.summary == "The customer pays the total."
    assert payment.docstring.paragraphs == ("A total of nothing is refused.",)


# %% what the skeleton cannot show


def test_a_run_calling_a_port_directly_is_a_shape_finding():
    """
    A statement of the run calling anything but a step or a condition is reported with
    its source.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.MISSHAPEN_FLOW))

    skeleton = FlowSkeleton.from_source(definitions, "WeighParcel")

    assert [finding.statement for finding in skeleton.shape_findings(definitions)] == [
        "weight = self.scale.weigh(parcel)"
    ]


def test_a_class_the_file_does_not_define_is_refused():
    """
    Naming a flow the file does not define raises :class:`FlowSourceIncomplete` missing
    the class.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.ORDERING))

    with pytest.raises(FlowSourceIncomplete) as refused:
        FlowSkeleton.from_source(definitions, "ReturnOrder")

    assert refused.value.missing == (FlowPart.CLASS,)


def test_a_flow_inheriting_its_run_is_refused():
    """
    A flow that takes its run from the flow it extends raises
    :class:`FlowSourceIncomplete` missing a run of its own.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.INHERITED_RUN))

    with pytest.raises(FlowSourceIncomplete) as refused:
        FlowSkeleton.from_source(definitions, "ShipExpressOrder")

    assert refused.value.missing == (FlowPart.OWN_RUN,)


def test_a_step_identifier_is_lower_case():
    """
    A step's identifier is its method's name in lower case words joined by hyphens.
    """
    method = FlowMethod(method_name="send_PDF_receipt", docstring=Docstring(summary=""))

    assert method.identifier == "send-pdf-receipt"


def test_shape_findings_name_each_statement_once_in_source_order():
    """
    A ``try`` reports only the statement inside it, a ``with`` its context manager, and
    every finding comes in the order of its line.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.GUARDED_FLOW))

    skeleton = FlowSkeleton.from_source(definitions, "ArchiveReport")

    assert [finding.statement for finding in skeleton.shape_findings(definitions)] == [
        "self.check_the_report(len(report))",
        "with open(report) as archive:",
        "archive.write(report)",
    ]
