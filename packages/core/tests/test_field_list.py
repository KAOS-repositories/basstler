"""
Tests that the line opening a docstring's field list is told apart from prose.
"""

from __future__ import annotations

import pytest

from basstler.field_list import FIELD_LIST_ITEM

# %% fields


@pytest.mark.parametrize(
    ("line", "is_a_field"),
    [
        (":param name: what it is", True),
        (":return: the value", True),
        (":raises ValueError: when", True),
        (":return:", True),
        ("::", False),
        (": spaced", False),
        ("prose :param inside:", False),
        (":attr:`Order.total` is what it costs", False),
        ("", False),
    ],
)
def test_a_line_starting_a_field_list_is_an_rst_field(line: str, is_a_field: bool):
    """
    Each docstring line is listed beside whether it starts a field.
    """
    assert (FIELD_LIST_ITEM.match(line) is not None) is is_a_field
