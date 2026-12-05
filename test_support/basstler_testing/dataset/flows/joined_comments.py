"""
A function whose action is described by a comment of two lines.
"""

from __future__ import annotations


def label(parcel):
    """
    Label *parcel*.
    """
    # checks the parcel
    # has a name
    if not parcel:
        raise ValueError(parcel)
    return parcel.upper()
