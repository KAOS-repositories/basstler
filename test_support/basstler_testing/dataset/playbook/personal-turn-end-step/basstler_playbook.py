"""
A personal playbook adding a turn-end step of its own and nothing else.
"""

from __future__ import annotations

from basstler.playbook.playbook import Playbook

from basstler_testing.personal_turn_end_step import KeepingGoingStep

BASSTLER_PLAYBOOK = Playbook((KeepingGoingStep(),))
"""
The components the personal playbook adds.
"""
