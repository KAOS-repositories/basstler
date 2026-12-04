"""
Record a decision the user just made in the clone's session record: the hook Claude Code
runs after a tool call through which the user decides something.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.plan.decision_recording < <hook input>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from cyclopts import App

from basstler.exit_codes import StackExitCode
from basstler.git.commands import GitCommandRunner
from basstler.json_model import ValidatedJSONModel
from basstler.plan.session_record import Decision, SessionClose

# %% what Claude Code sends


class ReportedDecision(ValidatedJSONModel):
    """
    The hook input Claude Code sends after a tool call through which the user decided
    something.
    """

    tool_name: Decision
    """
    What the user decided.
    """


# %% the command line

app = App(help=__doc__)
"""
The command, which reads the hook input from standard input.
"""


@app.default
def record_decision() -> StackExitCode:
    """
    Record the decision whose hook input is on standard input.

    :return: :attr:`StackExitCode.SUCCESS`.
    """
    reported = ReportedDecision.from_json(json.load(sys.stdin))
    SessionClose.in_checkout(GitCommandRunner(Path.cwd())).record_decision(
        reported.tool_name
    )
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    app()
