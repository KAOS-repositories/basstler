"""
A personal playbook adding setup steps of its own and nothing else.
"""

from __future__ import annotations

from basstler.playbook.playbook import Playbook

from basstler_testing.personal_setup_steps import PersonalSetupSteps

BASSTLER_PLAYBOOK = Playbook((PersonalSetupSteps(),))
"""
The components the personal playbook adds.
"""
