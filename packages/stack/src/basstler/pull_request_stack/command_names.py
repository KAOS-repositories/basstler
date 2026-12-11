"""
The names of the ``basstler stack`` commands.
"""

from __future__ import annotations

from basstler.basstler_command import BasstlerCommand
from basstler.class_property import classproperty

# %% the commands


class StackCommand(BasstlerCommand):
    """
    The ``basstler stack`` command group and its commands, by name.
    """

    @classproperty
    def group(cls) -> str:
        """:return: The word invoking the command group."""
        return "stack"

    SHOW = "show"
    """
    Print a stack read from its pull requests' bases.
    """
    RESTACK = "restack"
    """
    Rebase every branch of a stack onto what it builds on and publish what moved.
    """
