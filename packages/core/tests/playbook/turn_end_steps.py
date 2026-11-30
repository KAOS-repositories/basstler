"""
Turn-end steps the turn-end tests build playbooks from, which record that they ran.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from basstler.class_property import classproperty
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndingTurn,
    LaterStepsHeld,
    TurnEndNotice,
    TurnEndPhase,
    TurnEndStep,
)

# %% steps of each phase


@dataclass(frozen=True)
class RecordingStep(TurnEndStep):
    """
    A step answering what it is given, and recording its label each time it runs.
    """

    label: str
    """
    What tells it apart from the other steps.
    """

    runs: list[str] = field(default_factory=list, compare=False)
    """
    The labels of the steps run so far, in order, shared by the steps of one test.
    """

    answer: ContinuedTurn | LaterStepsHeld | None = None
    """
    What it answers: ``None`` to go on to the later steps.
    """

    def run(
        self, project_root: Path, turn: EndingTurn
    ) -> ContinuedTurn | LaterStepsHeld | None:
        self.runs.append(self.label)
        return self.answer


@dataclass(frozen=True)
class ChangingStep(RecordingStep):
    """
    A step that may change the work.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.CHANGE_THE_WORK


@dataclass(frozen=True)
class PushedWorkStep(RecordingStep):
    """
    A step acting on the pushed work.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.ACT_ON_PUSHED_WORK


# %% notices


@dataclass(frozen=True)
class FixedNotice(TurnEndNotice):
    """
    A notice showing the same text at every turn's end, or nothing.
    """

    text: str | None
    """
    What it shows, ``None`` to show nothing.
    """

    def describe(self, project_root: Path, turn: EndingTurn) -> str | None:
        return self.text
