"""
Run a console program, from one that has no console, in a console of its own that has no
window, and exit with its exit code.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass

from basstler.program_call import HasCommand, ProgramCall

# %% the call


@dataclass(frozen=True)
class HiddenConsoleCall(HasCommand):
    """
    A command run on Windows in a console that has no window, so neither it nor the
    console programs it starts show one, and whose exit code is reported as it is.
    """

    def run_to_exit_code(self) -> int:
        """
        :return: The command's exit code, once it has ended.
        """
        return subprocess.run(
            self.command.words, creationflags=subprocess.CREATE_NO_WINDOW
        ).returncode

    @classmethod
    def from_arguments(cls, arguments: Sequence[str]) -> HiddenConsoleCall:
        """
        :param arguments: This module's command-line arguments: the program to run,
            then its own arguments.
        :return: The call of that command.
        """
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument(
            "words",
            nargs=argparse.REMAINDER,
            help="the program to run, then its arguments",
        )
        return cls(ProgramCall.from_words(parser.parse_args(arguments).words))


if __name__ == "__main__":
    sys.exit(HiddenConsoleCall.from_arguments(sys.argv[1:]).run_to_exit_code())
