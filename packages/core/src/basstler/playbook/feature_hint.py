"""
The one-line hints that tell a user who upgrades which features a release gave them.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.playbook.component import PlaybookComponent


@dataclass(frozen=True)
class FeatureHint(PlaybookComponent):
    """
    One line telling a user a feature is now theirs to use, shown among Claude Code's
    spinner tips.

    .. note:: Remove a hint once a release or two have shipped after its feature's.
    """

    feature: str
    """
    The feature's stable key, which Claude Code remembers the hint's showings by.
    """

    usage: str
    """
    What the feature lets the user do, and how, in one sentence.
    """
