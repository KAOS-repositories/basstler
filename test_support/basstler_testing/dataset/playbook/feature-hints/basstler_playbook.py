"""
A project's playbook declaring two feature hints and nothing else.
"""

from __future__ import annotations

from basstler.playbook.feature_hint import FeatureHint
from basstler.playbook.playbook import Playbook

BASSTLER_PLAYBOOK = Playbook(
    (
        FeatureHint(
            "item-mode", "/plan-item-mode plan makes kickoff show a plan first."
        ),
        FeatureHint("upstream-reviews", "/upstream-reviews reports upstream CI."),
    )
)
"""
The playbook the project runs basstler with.
"""
