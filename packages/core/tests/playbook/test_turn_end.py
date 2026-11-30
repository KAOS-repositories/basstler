"""
Tests for :mod:`basstler.playbook.turn_end`: the playbook's turn-end steps, run phase by
phase up to the first that keeps the turn going or holds the later steps.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import basstler.playbook.turn_end
from basstler.playbook.playbook import Playbook
from basstler.playbook.plugin import HookEvent, PackageModuleCommand
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndedTurn,
    EndingTurn,
    LaterStepsHeld,
    TurnEnd,
    TurnEndDecision,
)

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.plugin_hooks import ending_turn, registered_hook_commands
import json

from basstler.text_file import TextFile

from .turn_end_steps import ChangingStep, FixedNotice, PushedWorkStep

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


# %% what the turn's end shows the user


def test_every_notice_of_a_turn_is_shown_in_playbook_order(
    tmp_path: Path, turn: EndingTurn
):
    """
    The notices' texts are shown together, one paragraph each, leaving out a notice
    with nothing to show.
    """
    notices = (FixedNotice("first"), FixedNotice(None), FixedNotice("second"))

    ended = TurnEnd(Playbook(notices)).notice(tmp_path, turn)

    assert ended == EndedTurn("first\n\nsecond")


def test_a_turn_without_a_notice_to_show_shows_nothing(
    tmp_path: Path, turn: EndingTurn
):
    """
    With nothing any notice shows, the turn's end prints nothing.
    """
    assert TurnEnd(Playbook((FixedNotice(None),))).notice(tmp_path, turn) is None


def test_a_notice_is_shown_as_the_hook_s_system_message():
    """
    Claude Code shows the user a Stop hook's ``systemMessage``.
    """
    assert EndedTurn("links").to_json() == {"systemMessage": "links"}


# %% what Claude Code sends and is told


def test_a_turn_names_its_session(turn: EndingTurn):
    """
    The turn's end reads which session the turn belongs to.
    """
    recorded = json.loads(TextFile(DatasetLocation.TURN_AWAITING_NO_SUBAGENT).read())

    assert turn.session_id == recorded["session_id"]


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
