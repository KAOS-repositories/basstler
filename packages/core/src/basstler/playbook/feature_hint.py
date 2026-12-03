"""
The one-line hints that tell a user who upgrades which features a release gave them.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.playbook.component import PlaybookComponent


@dataclass(frozen=True)
class FeatureHint(PlaybookComponent):
    """
    One line telling a user a feature is now theirs to use, shown once, in their first
    session on a release that declares it.

    .. note:: Remove a hint once a release or two have shipped after its feature's.
    """

    feature: str
    """
    The feature's stable key, which the user's notes remember once the hint is shown.
    """

    usage: str
    """
    The line shown: what the feature lets the user do, and how, in one sentence.
    """
