"""
The names of the ``basstler flows`` commands.
"""

from __future__ import annotations

from basstler.basstler_command import BasstlerCommand
from basstler.class_property import classproperty

# %% the commands


class FlowsCommand(BasstlerCommand):
    """
    The ``basstler flows`` command group and its commands, by name.
    """

    @classproperty
    def group(cls) -> str:
        """
        :attr:`BasstlerCommand.group`: ``flows``.
        """
        return "flows"

    EXTRACT = "extract"
    """
    Trace a flow example and write the file of the flow it runs.
    """
