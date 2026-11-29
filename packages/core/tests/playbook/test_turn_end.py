"""
Tests for :mod:`basstler.playbook.turn_end`: the playbook's turn-end steps, run phase by
phase up to the first that keeps the turn going.
"""

from __future__ import annotations

from pathlib import Path

import basstler.playbook.turn_end
from basstler.playbook.playbook import Playbook
from basstler.playbook.plugin import HookEvent, PackageModuleCommand
from basstler.playbook.turn_end import ContinuedTurn, TurnEnd, TurnEndDecision

from basstler_testing.plugin_hooks import registered_hook_commands
from .turn_end_steps import ChangingStep, PushedWorkStep

# %% the order the steps run in

KEPT_GOING = ContinuedTurn("Review the work before it is marked viewed.")
"""
What a step answers to keep the turn going.
"""


def test_the_steps_changing_the_work_run_before_those_acting_on_it(tmp_path: Path):
    """
    A step acting on the pushed work runs after one changing it, though listed first.
    """
    runs: list[str] = []
    playbook = Playbook(
        (PushedWorkStep("mark viewed", runs), ChangingStep("review", runs))
    )
    TurnEnd(playbook).run(tmp_path)
    assert runs == ["review", "mark viewed"]


def test_a_step_keeping_the_turn_going_leaves_the_later_steps_for_its_next_end(
    tmp_path: Path,
):
    """
    The first step keeping the turn going answers for the turn, and no step after it
    runs.
    """
    runs: list[str] = []
    playbook = Playbook(
        (ChangingStep("review", runs, KEPT_GOING), PushedWorkStep("mark viewed", runs))
    )
    assert (TurnEnd(playbook).run(tmp_path), runs) == (KEPT_GOING, ["review"])


def test_a_turn_every_step_lets_end_ends(tmp_path: Path):
    """
    With no step keeping it going, the turn ends.
    """
    playbook = Playbook((ChangingStep("review"), PushedWorkStep("mark viewed")))
    assert TurnEnd(playbook).run(tmp_path) is None


# %% what Claude Code is told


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
