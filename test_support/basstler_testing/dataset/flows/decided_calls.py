"""
Calls decided by comments in every place a comment can stand: ending a line, above a
statement, and inside a statement that spans several lines.
"""

from __future__ import annotations


def plan(answers, weeks, compute, format_label, describe, store, send, log):
    """
    Plan the weeks from the answers.
    """
    # to read the weeks first
    first = weeks.first()
    total = compute(  # to add the amounts
        answers.amounts(first),  # detail
        # to ask the rates
        answers.rates(),
    )
    label = format_label(
        total,
    )  # to show the total
    note = describe(total)  # detail
    # detail
    store(note)
    # checks the label is not empty
    if label:
        send(label)
    log(total)
