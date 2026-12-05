"""
Tests that the reasons a source gives for its calls, and its actions, are read from its
comments.
"""

from __future__ import annotations

from basstler.flows.call_reasons import CallDecision, CallReasons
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

    reasons = CallReasons.from_source(definitions).story_reasons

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

    assert [(definitions.line(line), text) for line, text in actions.items()] == [
        ("if total <= 0:", "checks the total is more than nothing")
    ]


def test_a_comment_ending_a_multi_line_string_and_a_capital_to_give_reasons():
    """
    A *to* comment after the closing quotes of a multi-line string gives the reason for
    that statement, and *To* opening with a capital gives a reason too.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.COMMENTED_CALLS))

    reasons = CallReasons.from_source(definitions).story_reasons

    assert {(definitions.line(line), reason) for line, reason in reasons.items()} == {
        ('note = """Thanks', "to keep a note"),
        ('for buying"""  # to keep a note', "to keep a note"),
        ("mailbox.send(label, note)", "To announce the parcel"),
    }


def test_each_line_takes_the_decision_of_the_comment_covering_it():
    """
    A comment ending a statement's last line, or standing above it, covers the whole
    statement; one ending any other line covers that line, and one standing inside a
    statement covers the line below it.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.DECIDED_CALLS))
    reasons = CallReasons.from_source(definitions)
    expected = {
        "first = weeks.first()": (CallDecision.STORY, "to read the weeks first"),
        "total = compute(  # to add the amounts": (
            CallDecision.STORY,
            "to add the amounts",
        ),
        "answers.amounts(first),  # detail": (CallDecision.DETAIL, None),
        "answers.rates(),": (CallDecision.STORY, "to ask the rates"),
        ")": (CallDecision.UNDECIDED, None),
        "label = format_label(": (CallDecision.STORY, "to show the total"),
        "total,": (CallDecision.STORY, "to show the total"),
        ")  # to show the total": (CallDecision.STORY, "to show the total"),
        "note = describe(total)  # detail": (CallDecision.DETAIL, None),
        "store(note)": (CallDecision.DETAIL, None),
        "if label:": (CallDecision.UNDECIDED, None),
        "send(label)": (CallDecision.UNDECIDED, None),
        "log(total)": (CallDecision.UNDECIDED, None),
    }
    lines = {
        definitions.line(line): line
        for line in range(1, len(definitions.lines) + 1)
        if definitions.line(line) in expected
    }

    decided = {
        source: (reasons.decision_on(line), reasons.story_reasons.get(line))
        for source, line in lines.items()
    }

    assert decided == expected


def test_comments_written_for_a_tool_are_no_actions():
    """
    The shebang and a ``ruff:`` directive above statements are not actions.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.COMMENTED_CALLS))

    actions = CallReasons.from_source(definitions).actions

    assert actions == {}
