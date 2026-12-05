"""
A turn-end step a personal playbook under test adds.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from basstler.class_property import classproperty
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndingTurn,
    TurnEndPhase,
    TurnEndStep,
)

PERSONAL_CONTINUED_TURN = ContinuedTurn("Log the reading session before ending.")
"""
What the step answers at every turn's end.
"""


@dataclass(frozen=True)
class KeepingGoingStep(TurnEndStep):
    """
    A step keeping every turn going with :data:`PERSONAL_CONTINUED_TURN`.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.CHANGE_THE_WORK

    def run(self, project_root: Path, turn: EndingTurn) -> ContinuedTurn:
        return PERSONAL_CONTINUED_TURN
