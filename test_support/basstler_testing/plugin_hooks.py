"""
The hooks the plugin under test registers with Claude Code, and the input they are
given, read by a test.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from basstler.locations import BasstlerVariable, PluginLocation
from basstler.playbook.plugin import HookEvent, HookRegistrations
from basstler.playbook.turn_end import EndingTurn
from basstler.text_file import TextFile

from .constants.paths import DatasetLocation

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


# %% the turn a Stop hook is given


def ending_turn(hook_input: DatasetLocation) -> EndingTurn:
    """
    :param hook_input: A dataset ``Stop`` hook input.
    :return: The turn it describes.
    """
    return EndingTurn.from_json(json.loads(TextFile(hook_input).read()))
