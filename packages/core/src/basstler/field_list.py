"""
The field list that closes a reStructuredText docstring, such as its ``:param:`` and
``:return:`` fields.
"""

from __future__ import annotations

from basstler.regular_expression import (
    Anchor,
    CharacterSet,
    RegularExpression,
    Separator,
)

FIELD_MARKER = ":"
"""
What opens a field of a field list, and closes its name.
"""

FIELD_LIST_ITEM = RegularExpression.sequence(
    Anchor.LINE_START,
    FIELD_MARKER,
    CharacterSet.any_except(FIELD_MARKER, Separator.WHITESPACE),
    CharacterSet.any_except(FIELD_MARKER).zero_or_more(),
    FIELD_MARKER,
    RegularExpression.negative_lookahead(CharacterSet.any_except(Separator.WHITESPACE)),
).compiled()
"""
A field's name between its markers, at the start of a line and followed by whitespace or
the line's end, which a role such as ``:attr:`` before a backtick is not.

>>> FIELD_LIST_ITEM.match(":param name: The name.")[0]
':param name:'
"""
