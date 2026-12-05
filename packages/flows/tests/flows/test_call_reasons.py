"""
Tests that the reasons a source gives for its calls, and its actions, are read from its
comments.
"""

from __future__ import annotations

from basstler.flows.call_reasons import CallReasons
from basstler.flows.source_definitions import SourceDefinitions
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet

# %% reasons and actions


def test_a_reason_covers_the_statement_it_ends_or_stands_above():
    """
    A comment opening with *to* gives the reason for the calls of the statement it ends,
    or of the statement right below it when it stands alone.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.ORDERING))

    reasons = CallReasons.from_source(definitions).reasons

    assert {(definitions.line(line), reason) for line, reason in reasons.items()} == {
        (
            "total += self.price_of(article)  # to add the article's price",
            "to add the article's price",
        ),
        (
            "total = self.price_the_basket(basket)  # to know what the customer owes",
            "to know what the customer owes",
        ),
        ("return self.pricing.total_of(basket)", "to add up the articles' prices"),
        (
            "self.mailbox.send(receipt)  # to hand the receipt to the customer",
            "to hand the receipt to the customer",
        ),
    }


def test_a_comment_above_a_statement_that_gives_no_reason_is_an_action():
    """
    A comment standing above a statement without opening with *to* describes an action;
    section markers are not actions.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.ORDERING))

    actions = CallReasons.from_source(definitions).actions

    assert [(definitions.line(action.line), action.text) for action in actions] == [
        ("if total <= 0:", "checks the total is more than nothing")
    ]


def test_a_comment_ending_a_multi_line_string_and_a_capital_to_give_reasons():
    """
    A *to* comment after the closing quotes of a multi-line string gives the reason for
    that statement, and *To* opening with a capital gives a reason too.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.COMMENTED_CALLS))

    reasons = CallReasons.from_source(definitions).reasons

    assert {(definitions.line(line), reason) for line, reason in reasons.items()} == {
        ('note = """Thanks', "to keep a note"),
        ('for buying"""  # to keep a note', "to keep a note"),
        ("mailbox.send(label, note)", "To announce the parcel"),
    }


def test_comments_written_for_a_tool_are_no_actions():
    """
    The shebang and a ``ruff:`` directive above statements are not actions.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.COMMENTED_CALLS))

    actions = CallReasons.from_source(definitions).actions

    assert actions == ()
