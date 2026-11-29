"""
What runs when a turn ends: the playbook's turn-end steps, one phase after the other, so
a step acting on the pushed work never runs before a step that is still changing it.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.playbook.turn_end
"""

from __future__ import annotations

import json
import os
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Literal

from cyclopts import App

from basstler.class_property import classproperty
from basstler.exit_codes import StackExitCode
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ClaudeCodeVariable
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.playbook import Playbook, PlaybookFile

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
    def run(self, project_root: Path) -> ContinuedTurn | None:
        """
        :param project_root: The checkout the session works in.
        :return: What keeps the turn going, ``None`` to let it end.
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

    def run(self, project_root: Path) -> ContinuedTurn | None:
        """
        Run :attr:`ordered_steps` up to the first that keeps the turn going; the steps
        after it run at the turn's next end.

        :param project_root: The checkout the session works in.
        :return: What keeps the turn going, ``None`` when every step lets it end.
        """
        for step in self.ordered_steps:
            continued = step.run(project_root)
            if continued is not None:
                return continued
        return None


# %% the command line

app = App(help=__doc__)
"""
The command, run with the project root as its working directory.
"""


@app.default
def end_turn() -> StackExitCode:
    """
    Run the project's turn-end steps, and print what keeps the turn going when one does.

    :return: :attr:`StackExitCode.SUCCESS`, also when nothing is printed.
    """
    project_root = Path(
        os.environ.get(ClaudeCodeVariable.PROJECT_DIRECTORY, Path.cwd())
    )
    continued = TurnEnd(PlaybookFile(project_root).read()).run(project_root)
    if continued is not None:
        sys.stdout.write(json.dumps(continued.to_json()))
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    app()
