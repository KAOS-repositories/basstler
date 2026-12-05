#!/usr/bin/env python
"""
Calls whose comments end a multi-line string, address a tool, or open with a capital.
"""

from __future__ import annotations


def announce(parcel, mailbox):
    """
    Announce *parcel* through *mailbox*.
    """
    note = """Thanks
    for buying"""  # to keep a note
    # ruff: noqa: E501
    label = parcel.upper()
    # To announce the parcel
    mailbox.send(label, note)
