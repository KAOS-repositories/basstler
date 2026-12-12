"""
A test pytest cannot collect, in a project that defines no flow example.
"""

from __future__ import annotations

from tariff_not_written_yet import price


def test_a_child_pays_five():
    """
    A child's ticket costs five.
    """
    assert price(age=8) == 5
