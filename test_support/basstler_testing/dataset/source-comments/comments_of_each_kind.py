"""
Comments of each kind: a section header, prose of two lines, a tool directive and prose
after code.
"""

from __future__ import annotations

# %% labelling


def label(parcel):
    """
    Label *parcel*.
    """
    # checks the parcel
    # has a name
    if not parcel:
        raise ValueError(parcel)
    # pragma: no cover
    return parcel.upper()  # in capitals
