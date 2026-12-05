"""
Tests for :mod:`basstler.playbook.turn_end`: the playbook's turn-end steps, run phase by
phase up to the first that keeps the turn going or holds the later steps.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

import basstler.playbook.turn_end
from basstler.locations import ClaudeCodeVariable, ProjectLocation
from basstler.playbook.personal_playbook import PersonalPlaybook
from basstler.playbook.playbook import Playbook
from basstler.playbook.plugin import HookEvent, PackageModuleCommand
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndingTurn,
    LaterStepsHeld,
    TurnEnd,
    TurnEndDecision,
    end_turn,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation, PlaybookSnippet
from basstler_testing.personal_playbook import PersonalPlaybookClone
from basstler_testing.personal_turn_end_step import PERSONAL_CONTINUED_TURN
from basstler_testing.plugin_hooks import ending_turn, registered_hook_commands
from .turn_end_steps import ChangingStep, PushedWorkStep

# %% the order the steps run in

KEPT_GOING = ContinuedTurn("Review the work before it is marked viewed.")
"""
What a step answers to keep the turn going.
"""


@pytest.fixture
def turn() -> EndingTurn:
    """
    :return: A turn ending with nothing running in the background but a shell command.
    """
    return ending_turn(DatasetLocation.TURN_AWAITING_NO_SUBAGENT)


def test_the_steps_changing_the_work_run_before_those_acting_on_it(
    tmp_path: Path, turn: EndingTurn
):
    """
    A step acting on the pushed work runs after one changing it, though listed first.
    """
    runs: list[str] = []
    playbook = Playbook(
        (PushedWorkStep("mark viewed", runs), ChangingStep("review", runs))
    )
    TurnEnd(playbook).run(tmp_path, turn)
    assert runs == ["review", "mark viewed"]


def test_a_step_keeping_the_turn_going_leaves_the_later_steps_for_its_next_end(
    tmp_path: Path, turn: EndingTurn
):
    """
    The first step keeping the turn going answers for the turn, and no step after it
    runs.
    """
    runs: list[str] = []
    playbook = Playbook(
        (ChangingStep("review", runs, KEPT_GOING), PushedWorkStep("mark viewed", runs))
    )
    assert (TurnEnd(playbook).run(tmp_path, turn), runs) == (KEPT_GOING, ["review"])


def test_a_step_holding_the_later_steps_ends_the_turn_without_them(
    tmp_path: Path, turn: EndingTurn
):
    """
    A step waiting for unfinished work lets the turn end, and no step after it runs.
    """
    runs: list[str] = []
    playbook = Playbook(
        (
            ChangingStep("review", runs, LaterStepsHeld()),
            PushedWorkStep("mark viewed", runs),
        )
    )
    assert (TurnEnd(playbook).run(tmp_path, turn), runs) == (None, ["review"])


def test_a_turn_every_step_lets_end_ends(tmp_path: Path, turn: EndingTurn):
    """
    With no step keeping it going, the turn ends.
    """
    playbook = Playbook((ChangingStep("review"), PushedWorkStep("mark viewed")))
    assert TurnEnd(playbook).run(tmp_path, turn) is None


# %% what Claude Code sends and is told


@pytest.mark.parametrize(
    ("hook_input", "awaits_subagent"),
    [
        (DatasetLocation.TURN_AWAITING_SUBAGENT, True),
        (DatasetLocation.TURN_AWAITING_NO_SUBAGENT, False),
    ],
)
def test_a_turn_awaits_a_subagent_only_while_one_runs_in_the_background(
    hook_input: DatasetLocation, awaits_subagent: bool
):
    """
    A code review running as a background agent is awaited; a shell command is not.
    """
    assert ending_turn(hook_input).awaits_subagent is awaits_subagent


def test_the_turn_is_kept_going_with_the_reason_given():
    """
    The answer blocks the turn's end, with the step's reason as Claude's instruction.
    """
    assert KEPT_GOING.to_json() == {
        "decision": TurnEndDecision.BLOCK,
        "reason": KEPT_GOING.reason,
    }


def test_the_plugin_runs_the_turn_end_when_a_turn_ends():
    """
    The plugin registers the turn's end as its hook on the Stop event.
    """
    assert PackageModuleCommand(
        basstler.playbook.turn_end
    ).command_line in registered_hook_commands(HookEvent.STOP)


# %% the checkout's steps


def test_the_turn_end_runs_the_approved_personal_playbooks_steps(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    clone = PersonalPlaybookClone.create(tmp_path)
    PersonalPlaybook(clone.root).approve(
        clone.publish(PlaybookSnippet.PERSONAL_TURN_END_STEP / ProjectLocation.PLAYBOOK)
    )
    clone.declare_project_playbook(PlaybookSnippet.EMPTY / ProjectLocation.PLAYBOOK)
    monkeypatch.setenv(ClaudeCodeVariable.PROJECT_DIRECTORY, str(clone.root))
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(TextFile(DatasetLocation.TURN_AWAITING_NO_SUBAGENT).read()),
    )

    end_turn()

    assert json.loads(capsys.readouterr().out) == PERSONAL_CONTINUED_TURN.to_json()
