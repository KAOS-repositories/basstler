"""
The ``basstler session-close`` commands that keep a clone's session record, and the
turn-end step that keeps a session going while the plans do not say what it did.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from cyclopts import App

from basstler.class_property import classproperty
from basstler.exit_codes import ExitCode
from basstler.git.commands import GitCommandRunner
from basstler.plan.session_record import SessionClose, SessionCloseCommandName
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndingTurn,
    LaterStepsHeld,
    TurnEndPhase,
    TurnEndStep,
)
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""

# %% the commands


class SessionCloseExitCode(ExitCode):
    """
    What a ``basstler session-close`` command's exit status tells its caller.
    """

    SUCCESS = 0
    """
    The command did what it was asked, and the plans say what the session did.
    """

    UNRECORDED_WORK = 1
    """
    The session did something the plans do not say yet.
    """


session_close_app = App(
    name=SessionCloseCommandName.GROUP,
    help="Keep what a session settled with the plans, and say what it has not.",
)
"""
The ``session-close`` command group.
"""


def session_close() -> SessionClose:
    """
    :return: The close of the session working in the current directory's clone.
    """
    return SessionClose.in_checkout(GitCommandRunner(Path.cwd()))


@session_close_app.command(name=SessionCloseCommandName.BEGIN)
def begin() -> SessionCloseExitCode:
    """
    Start the session record at the checked-out commit, unless the clone has one.
    """
    session_close().begin()
    return SessionCloseExitCode.SUCCESS


@session_close_app.command(name=SessionCloseCommandName.SETTLE)
def settle() -> SessionCloseExitCode:
    """
    Record that a plan was saved at the checked-out commit.
    """
    session_close().settle()
    return SessionCloseExitCode.SUCCESS


@session_close_app.command(name=SessionCloseCommandName.CONFIRM)
def confirm() -> SessionCloseExitCode:
    """
    Record that the plans already say what is true, and that the checked-out branch, when
    no item owns it, is deliberately untracked.
    """
    session_close().confirm()
    return SessionCloseExitCode.SUCCESS


@session_close_app.command(name=SessionCloseCommandName.CHECK)
def check() -> SessionCloseExitCode:
    """
    Print what the session did that the plans do not say yet.
    """
    unrecorded = session_close().unrecorded_work
    for work in unrecorded:
        logger.info(work.description)
    if unrecorded:
        return SessionCloseExitCode.UNRECORDED_WORK
    logger.info("The plans say what this session did.")
    return SessionCloseExitCode.SUCCESS


# %% the turn's end


@dataclass(frozen=True)
class SessionCloseStep(TurnEndStep):
    """
    Keeps the turn going, once for the same unrecorded work, while the plans do not say
    what the session did.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.ACT_ON_PUSHED_WORK

    def run(
        self, project_root: Path, turn: EndingTurn
    ) -> ContinuedTurn | LaterStepsHeld | None:
        return SessionClose.in_checkout(GitCommandRunner(project_root)).answer()


if __name__ == "__main__":
    session_close_app()
