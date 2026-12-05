"""
A project's playbook holding only a kickoff review that may run at maximum effort.
"""

from __future__ import annotations

from basstler.playbook.built_in_skill import ReviewEffort, ReviewEffortBounds
from basstler.playbook.playbook import Playbook
from basstler.plan.kickoff_review import KickoffReviewStep

BASSTLER_PLAYBOOK = Playbook(
    (KickoffReviewStep(ReviewEffortBounds(highest=ReviewEffort.MAXIMUM)),)
)
"""
The playbook the project runs basstler with.
"""
