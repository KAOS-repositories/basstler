"""
A project's playbook declaring two focus areas and nothing else.
"""

from __future__ import annotations

from basstler.playbook.playbook import Playbook

from basstler_testing.plan.focus_areas import DECLARED_AREAS

BASSTLER_PLAYBOOK = Playbook(DECLARED_AREAS.focus_areas)
"""
The playbook the project runs basstler with.
"""
