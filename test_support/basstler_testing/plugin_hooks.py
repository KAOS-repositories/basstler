"""
The hooks the plugin under test registers with Claude Code, read by a test.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from basstler.locations import BasstlerVariable, PluginLocation
from basstler.playbook.plugin import HookEvent, HookRegistrations
from basstler.text_file import TextFile

# %% the registered commands


def registered_hook_commands(event: HookEvent) -> tuple[str, ...]:
    """
    :param event: The event whose hooks are read.
    :return: The command line of every hook the plugin runs on *event*, as registered.
    """
    plugin_root = Path(os.environ[BasstlerVariable.PLUGIN_ROOT])
    registrations = HookRegistrations.from_json(
        json.loads(TextFile(plugin_root / PluginLocation.HOOK_REGISTRATIONS).read())
    )
    return tuple(
        handler.command
        for group in registrations.hooks[event]
        for handler in group.hooks
    )
