"""
The questions a client answers.
"""

from __future__ import annotations

from enum import Enum

WEEKS_AHEAD = 12
"""
The most weeks a plan reaches ahead.
"""


class Question(Enum):
    """
    Each question, with its text and the order it is asked in.
    """

    BUDGET = ("What budget does the client set for each month? None means no limit.", 1)

    HORIZON = ("weeks", 2)
    """
    How many weeks ahead the plan reaches. Counted from the coming Monday.
    """

    START = ("Which Monday does the plan start on?", 3)
