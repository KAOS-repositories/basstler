"""
Tests that a flow's skeleton is read from its source alone.
"""

from __future__ import annotations

import sys

import pytest

from basstler.flows.docstring import Docstring
from basstler.flows.exceptions import FlowNotDefined, FlowRunInherited
from basstler.flows.skeleton import FlowField, FlowMethod, FlowSkeleton
from basstler.flows.source_definitions import SourceDefinitions
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet

# %% the sky view


def test_the_sky_view_is_read_from_the_flow_class_without_importing_it():
    """
    The flow's docstring gives its title, description and fields, its steps come in the
    order its run calls them, and its module is never imported.
    """
    skeleton = FlowSkeleton.from_source(
        SourceDefinitions(PythonSourceFile(FlowsSnippet.ORDERING)), "PlaceOrder"
    )

    assert skeleton.docstring.summary_phrase == "Place a customer's order"
    assert skeleton.docstring.paragraphs == (
        "The basket is priced, nothing more happens when it is empty, and otherwise "
        "the payment is taken and the receipt sent.",
    )
    assert skeleton.docstring.fields == {
        FlowField.TRIGGER: "python -m toy_shop.ordering <basket>",
        FlowField.INPUT: "A customer's basket of articles",
        FlowField.OUTPUT: "The receipt sent to the customer",
        FlowField.TAGS: "shop, orders",
    }
    assert [step.method_name for step in skeleton.steps] == [
        "price_the_basket",
        "take_the_payment",
        "send_the_receipt",
    ]
    assert [condition.method_name for condition in skeleton.conditions] == [
        "basket_is_empty"
    ]
    assert "toy_shop.ordering" not in sys.modules


def test_a_step_is_titled_by_its_method_name_and_summarised_by_its_docstring():
    """
    A step's title is its method's name in words, its summary the docstring's first
    paragraph and its details the rest.
    """
    skeleton = FlowSkeleton.from_source(
        SourceDefinitions(PythonSourceFile(FlowsSnippet.ORDERING)), "PlaceOrder"
    )

    payment = skeleton.step_named("take_the_payment")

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
    Naming a flow the file does not define raises :class:`FlowNotDefined`.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.ORDERING))

    with pytest.raises(FlowNotDefined):
        FlowSkeleton.from_source(definitions, "ReturnOrder")


def test_a_flow_inheriting_its_run_is_refused():
    """
    A flow that takes its run from the flow it extends raises :class:`FlowRunInherited`.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.INHERITED_RUN))

    with pytest.raises(FlowRunInherited):
        FlowSkeleton.from_source(definitions, "ShipExpressOrder")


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
