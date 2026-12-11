"""
An account a person signs in with, whichever service keeps it.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    """
    One person's account with a service or on a computer.
    """

    login: str
    """
    The name the account signs in with.
    """
