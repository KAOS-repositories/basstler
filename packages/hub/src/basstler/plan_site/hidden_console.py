"""
Running a console program, from one that has no console, in a console of its own that
has no window.
"""

from __future__ import annotations

import subprocess
import sys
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


if __name__ == "__main__":
    sys.exit(HiddenConsoleCall(ProgramCall.from_words(sys.argv[1:])).run_to_exit_code())
