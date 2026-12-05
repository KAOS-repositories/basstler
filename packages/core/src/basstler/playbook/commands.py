"""
The names of the ``basstler skills`` and ``basstler playbook`` commands.
"""

from __future__ import annotations


from basstler.basstler_command import BasstlerCommand
from basstler.class_property import classproperty


class SkillsCommand(BasstlerCommand):
    """
    The ``basstler skills`` command group and its commands, by name.
    """

    @classproperty
    def group(cls) -> str:
        return "skills"

    BUILD = "build"
    """
    Write the plugin's generated files and check its skills against the playbook.
    """


class PlaybookCommand(BasstlerCommand):
    """
    The ``basstler playbook`` command group and its commands, by name.
    """

    @classproperty
    def group(cls) -> str:
        return "playbook"

    SHOW_PERSONAL = "show-personal"
    """
    Print the fetched personal playbook's git blob id and source.
    """
    APPROVE_PERSONAL = "approve-personal"
    """
    Let this clone run the fetched personal playbook with the given git blob id.
    """
