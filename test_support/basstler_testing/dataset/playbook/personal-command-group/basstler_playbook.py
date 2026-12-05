"""
A personal playbook adding a command group of its own and nothing else.
"""

from __future__ import annotations

from basstler.playbook.command_group import CommandGroup
from basstler.playbook.playbook import Playbook

from basstler_testing.personal_command_group import greeting_app

BASSTLER_PLAYBOOK = Playbook((CommandGroup(greeting_app),))
"""
The components the personal playbook adds.
"""
