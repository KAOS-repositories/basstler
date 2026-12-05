"""
A personal playbook adding a hook registration and nothing else.
"""

from __future__ import annotations

import basstler.playbook.turn_end
from basstler.playbook.playbook import Playbook
from basstler.playbook.plugin import PackageModuleCommand, StopHook

BASSTLER_PLAYBOOK = Playbook(
    (StopHook(PackageModuleCommand(basstler.playbook.turn_end)),)
)
"""
The components the personal playbook adds.
"""
