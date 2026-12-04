"""
What runs when a turn ends: the playbook's turn-end steps, one phase after the other, so
a step acting on the pushed work never runs before a step that is still changing it.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.playbook.turn_end < <hook input>
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Annotated, Literal

from cyclopts import App
from pydantic import Field

from basstler.class_property import classproperty
from basstler.exit_codes import StackExitCode
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ClaudeCodeVariable
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.playbook import Playbook, PlaybookFile

# %% what Claude Code sends


class BackgroundTaskKind(StrEnum):
    """
    The kinds of background task a turn's end tells apart.
    """

    SUBAGENT = "subagent"
    """
    An agent working on its own, such as a skill run in the background.
    """


class BackgroundTask(ValidatedJSONModel):
    """
    Work the session started that is still running as its turn ends.
    """

    kind: Annotated[str, Field(alias="type")]
    """
    What runs, a :class:`BackgroundTaskKind` value among others.
    """


class EndingTurn(ValidatedJSONModel):
    """
    The input Claude Code gives a ``Stop`` hook.
    """

    transcript_path: Path
    """
    Where Claude Code writes the session's transcript.
    """

    background_tasks: tuple[BackgroundTask, ...] = ()
    """
    The work still running, which the session is paused waiting for.
    """

    was_kept_going: Annotated[bool, Field(alias="stop_hook_active")] = False
    """
    Whether the turn goes on because a turn-end step kept it going.
    """

    @property
    def awaits_subagent(self) -> bool:
        """
        Whether a background agent is still running, whose result starts another turn.
        """
        return any(
            task.kind == BackgroundTaskKind.SUBAGENT for task in self.background_tasks
        )


# %% what Claude Code expects


class TurnEndDecision(StrEnum):
    """
    What a hook decides about a turn that is ending.
    """

    BLOCK = "block"
    """
    The turn goes on, with the hook's reason as Claude's next instruction.
    """


class ContinuedTurn(ValidatedJSONModel):
    """
    What the turn's end prints to keep the turn going.
    """

    reason: str
    """
    What Claude does next.
    """

    decision: Literal[TurnEndDecision.BLOCK] = TurnEndDecision.BLOCK
    """
    That the turn does not end.
    """


@dataclass(frozen=True)
class LaterStepsHeld:
    """
    A step's answer that lets the turn end but leaves the steps after it for a later
    turn's end, while the work it waits for is unfinished.
    """


# %% the steps


class TurnEndPhase(IntEnum):
    """
    When in a turn's end a step runs, in the order the phases run.
    """

    CHANGE_THE_WORK = 1
    """
    A step that may change the pull request, such as reviewing and fixing it.
    """

    ACT_ON_PUSHED_WORK = 2
    """
    A step acting on what is pushed, which runs only once no earlier step changes it.
    """


@dataclass(frozen=True)
class TurnEndStep(PlaybookComponent, ABC):
    """
    One thing a playbook does when a turn ends.
    """

    @classproperty
    @abstractmethod
    def phase(cls) -> TurnEndPhase:
        """
        When in the turn's end the step runs.
        """

    @abstractmethod
    def run(
        self, project_root: Path, turn: EndingTurn
    ) -> ContinuedTurn | LaterStepsHeld | None:
        """
        :param project_root: The checkout the session works in.
        :param turn: The turn that is ending.
        :return: What keeps the turn going, :class:`LaterStepsHeld` to end it without
            the later steps, ``None`` to go on to them.
        """


@dataclass(frozen=True)
class TurnEnd:
    """
    The turn-end steps of a playbook.
    """

    playbook: Playbook
    """
    The playbook whose steps run.
    """

    @property
    def ordered_steps(self) -> list[TurnEndStep]:
        """
        The steps by phase, in playbook order within one.
        """
        return sorted(
            self.playbook.components_of(TurnEndStep), key=lambda step: step.phase
        )

    def run(self, project_root: Path, turn: EndingTurn) -> ContinuedTurn | None:
        """
        Run :attr:`ordered_steps` up to the first that keeps the turn going or holds the
        later steps; those run at a later turn's end.

        :param project_root: The checkout the session works in.
        :param turn: The turn that is ending.
        :return: What keeps the turn going, ``None`` when the turn ends.
        """
        for step in self.ordered_steps:
            answer = step.run(project_root, turn)
            if isinstance(answer, LaterStepsHeld):
                return None
            if answer is not None:
                return answer
        return None


# %% the command line

app = App(help=__doc__)
"""
The command, which reads the hook input from standard input.
"""


@app.default
def end_turn() -> StackExitCode:
    """
    Run the project's turn-end steps, and print what keeps the turn going when one does.

    :return: :attr:`StackExitCode.SUCCESS`, also when nothing is printed.
    """
    turn = EndingTurn.from_json(json.loads(sys.stdin.read()))
    project_root = Path(
        os.environ.get(ClaudeCodeVariable.PROJECT_DIRECTORY, Path.cwd())
    )
    continued = TurnEnd(PlaybookFile(project_root).read()).run(project_root, turn)
    if continued is not None:
        sys.stdout.write(json.dumps(continued.to_json()))
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    # Under ``python -m`` this file runs as ``__main__``, a second copy of the module;
    # the playbook's steps subclass the classes of the module itself, so run its app.
    importlib.import_module(__spec__.name).app()
