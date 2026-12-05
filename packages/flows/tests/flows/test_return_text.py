"""
Tests that what a function returns shows as one short sentence of plain words, kept
whole for hovering, and that a return pointing elsewhere shows what it points to.
"""

from __future__ import annotations

import pytest

from basstler.flows.docstring import ReturnText
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.tracing import ProjectCall
from basstler_testing.constants.paths import FlowsSnippet

# %% returns of the questionnaire's answers


def return_text_of(method_name: str) -> ReturnText | None:
    """
    :return: What the questionnaire's answer *method_name* returns, as a flow shows it.
    """
    qualified_name = f"Answers.{method_name}"
    call = ProjectCall(
        function=f"questionnaire.answers.{qualified_name}",
        path=FlowsSnippet.ANSWERS,
        qualified_name=qualified_name,
    )
    return SourceCatalog().return_text_of(call)


@pytest.mark.parametrize(
    ("method_name", "expected"),
    [
        pytest.param(
            "price",
            ReturnText(
                shown="The price in euros, e.g. 5 for a child, i.e. half an adult's",
                in_full="The price in euros, e.g. 5 for a child, i.e. half an adult's",
            ),
            id="abbreviations end no sentence",
        ),
        pytest.param(
            "total",
            ReturnText(shown="The total", in_full="The total"),
            id="a field list after two blank lines",
        ),
        pytest.param(
            "address",
            ReturnText(
                shown="https://plans.example.org/clients/the-client-who-asked/"
                "weekly-plans/latest-version-of-the-…",
                in_full="https://plans.example.org/clients/the-client-who-asked/"
                "weekly-plans/latest-version-of-the-plan for the adviser",
            ),
            id="cut at the limit where no word ends before it",
        ),
        pytest.param(
            "weekly_plan",
            ReturnText(
                shown="The plan of every week the client asked for, each with its "
                "amounts and rates…",
                in_full="The plan of every week the client asked for, each with its "
                "amounts and rates, and the notes the adviser wrote for it in the "
                "order of the weeks",
            ),
            id="cut at the last clause before the limit",
        ),
        pytest.param(
            "first_week",
            ReturnText(
                shown="The first week, which the adviser opens every meeting of the "
                "season with before the plan…",
                in_full="The first week, which the adviser opens every meeting of the "
                "season with before the plan of the weeks after it is read out",
            ),
            id="cut at a word where the only clause ends too early",
        ),
        pytest.param(
            "label",
            ReturnText(
                shown="The label budget reads, with None written as no limit",
                in_full="The label budget reads, with None written as no limit",
            ),
            id="references and literals as plain words",
        ),
    ],
)
def test_a_return_shows_its_first_sentence_in_plain_words(
    method_name: str, expected: ReturnText
):
    """
    The first sentence shows, cut near the limit at a clause, else at a word; the whole
    sentence is kept for hovering.
    """
    assert return_text_of(method_name) == expected


@pytest.mark.parametrize(
    ("method_name", "shown"),
    [
        pytest.param(
            "budget",
            "What budget does the client set for each month?",
            id="an enum member's first text, named in full",
        ),
        pytest.param(
            "horizon",
            "How many weeks ahead the plan reaches",
            id="an attribute's docstring, named through a relative import",
        ),
        pytest.param(
            "start",
            "Which Monday does the plan start on?",
            id="a reference opening a line of the return",
        ),
        pytest.param(
            "weeks_ahead",
            "The most weeks a plan reaches ahead",
            id="a name imported on its own",
        ),
        pytest.param(
            "unknown",
            "The answer to UNKNOWN",
            id="a name that resolves to nothing keeps the return's own words",
        ),
    ],
)
def test_a_return_pointing_to_an_attribute_shows_what_it_describes(
    method_name: str, shown: str
):
    """
    A return of a few words around one reference shows the referenced attribute's
    docstring, else the first text of its value.
    """
    assert return_text_of(method_name) == ReturnText(shown=shown, in_full=shown)


def test_a_function_without_a_return_field_shows_none():
    """
    A function whose docstring describes no return shows none.
    """
    call = ProjectCall(
        function="questionnaire.answers.Answers",
        path=FlowsSnippet.ANSWERS,
        qualified_name="Answers",
    )

    assert SourceCatalog().return_text_of(call) is None
