"""
Keep the plan boards of a session's checkout current from the session's own start, turn
end and end hooks, in a process of its own so no hook waits on GitHub.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.plan_site.board_sync
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated

from cyclopts import App
from pydantic import Field

import basstler.plan_site.plan_board
from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.github.login_lending import GitHubLoginLendingRunner
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ClaudeCodeVariable
from basstler.playbook.plugin import HookEvent
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndingTurn,
    LaterStepsHeld,
    TurnEndPhase,
    TurnEndStep,
)
from basstler.plan_site.locations import BoardSyncStateLocation
from basstler.plan_site.plan_board import BoardCommand, BoardOption

# %% starting an update


@dataclass(frozen=True)
class BoardSync:
    """
    Starts :attr:`BoardCommand.SYNC` for one checkout in the background, unless a
    session started one less than :attr:`minimum_spacing` ago.
    """

    git: GitCommandRunner
    """
    The checkout the session works in.
    """

    minimum_spacing: timedelta = timedelta(minutes=2)
    """
    How long after one update a session's hooks start no other, so a burst of turns
    reads GitHub once.
    """

    @property
    def started_stamp(self) -> Path:
        """
        The file whose modification time is when the last update started.
        """
        return self.git.repository_state_path(BoardSyncStateLocation.STARTED)

    def is_due(self, now: datetime) -> bool:
        """
        :param now: The current time.
        :return: Whether no update started within :attr:`minimum_spacing` of *now*.
        """
        if not self.started_stamp.exists():
            return True
        started = datetime.fromtimestamp(self.started_stamp.stat().st_mtime)
        return now - started >= self.minimum_spacing

    def start(self, now: datetime) -> subprocess.Popen[bytes] | None:
        """
        :param now: The current time.
        :return: The update, started in a session of its own with ``gh``'s login lent
            to its git and its output in :attr:`BoardSyncStateLocation.LOG`; ``None``
            when it is not due.
        """
        if not self.is_due(now):
            return None
        return self.start_now()

    def start_now(self) -> subprocess.Popen[bytes]:
        """
        :return: The update, started whenever the last one started, as :meth:`start`
            starts it.
        """
        self.started_stamp.parent.mkdir(parents=True, exist_ok=True)
        self.started_stamp.touch()
        log = self.git.repository_state_path(BoardSyncStateLocation.LOG)
        with log.open("w", encoding="utf-8") as output:
            return subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    basstler.plan_site.plan_board.__spec__.name,
                    BoardCommand.SYNC,
                    BoardOption.PROJECT_ROOT,
                    str(self.git.working_directory),
                ],
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                env={
                    **os.environ,
                    **GitHubLoginLendingRunner.lent_variables(os.environ),
                },
                start_new_session=True,
            )


# %% the hooks


@dataclass(frozen=True)
class BoardSyncStep(TurnEndStep):
    """
    Starts an update of the checkout's plan boards at a turn's end, once every step that
    changes the pushed work has run.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.ACT_ON_PUSHED_WORK

    def run(
        self, project_root: Path, turn: EndingTurn
    ) -> ContinuedTurn | LaterStepsHeld | None:
        BoardSync(GitCommandRunner(project_root)).start(datetime.now())
        return None


class SessionHookInput(ValidatedJSONModel):
    """
    The input Claude Code gives a session start or end hook.
    """

    event: Annotated[HookEvent, Field(alias="hook_event_name")]
    """
    The event the hook runs on.
    """

    def start(self, sync: BoardSync, now: datetime) -> subprocess.Popen[bytes] | None:
        """
        :param sync: The checkout's sync.
        :param now: The current time.
        :return: The update: always at a session's end, so its last plan state reaches
            the boards, else only when due.
        """
        if self.event is HookEvent.SESSION_END:
            return sync.start_now()
        return sync.start(now)


# %% the command line

app = App(help=__doc__)
"""
The command, which reads the hook input from standard input.
"""


@app.default
def sync_boards() -> None:
    """
    Start the update of the checkout's plan boards, as the hook input's event calls for.
    """
    SessionHookInput.from_json(json.loads(sys.stdin.read())).start(
        BoardSync(
            GitCommandRunner(
                Path(os.environ.get(ClaudeCodeVariable.PROJECT_DIRECTORY, Path.cwd()))
            )
        ),
        datetime.now(),
    )


if __name__ == "__main__":
    app()
