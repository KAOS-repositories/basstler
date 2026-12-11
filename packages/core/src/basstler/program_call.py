"""
A program started with arguments, and the mixin of what holds one.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class ProgramCall:
    """
    A program and the arguments it is started with.
    """

    program: str
    """
    The program's path, or the name it is found under on ``PATH``.
    """

    arguments: tuple[str, ...] = ()
    """
    What the program is started with, one word each.
    """

    @classmethod
    def from_words(cls, words: Iterable[str]) -> ProgramCall:
        """
        :param words: The program, then each of its arguments.
        :return: The call those words make.
        """
        program, *arguments = words
        return cls(program, tuple(arguments))

    @property
    def words(self) -> tuple[str, ...]:
        """
        The program, then each of its arguments.
        """
        return (self.program, *self.arguments)

    def run(self) -> subprocess.CompletedProcess[str]:
        """
        :return: How the program answered, its output read as UTF-8.
        """
        return subprocess.run(self.words, capture_output=True, encoding="utf-8")


@dataclass(frozen=True)
class HasCommand:
    """
    Something that runs one command.
    """

    command: ProgramCall
    """
    The command it runs.
    """
