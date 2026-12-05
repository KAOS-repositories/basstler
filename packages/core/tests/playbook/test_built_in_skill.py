"""
Tests for :mod:`basstler.playbook.built_in_skill`: the skills Claude Code ships, how a
playbook invokes them, and the effort a code review matches to the session's.
"""

from __future__ import annotations

import pytest

from basstler.locations import ClaudeCodeVariable
from basstler.playbook.built_in_skill import (
    CodeReviewFlag,
    CodeReviewInvocation,
    CodeReviewSkill,
    ReviewEffort,
    ReviewEffortBounds,
)

# %% naming


def test_a_built_in_skill_is_named_as_claude_code_names_it():
    """
    ``CodeReviewSkill`` is the ``/code-review`` Claude Code ships.
    """
    assert CodeReviewSkill.skill_name == "code-review"


# %% the code review's invocation


def test_a_code_review_runs_on_its_pull_request_with_its_fixes_applied():
    """
    By default the review runs at medium effort and applies its findings.
    """
    assert CodeReviewInvocation(335).command_line == (
        f"/{CodeReviewSkill.skill_name} {ReviewEffort.MEDIUM} {CodeReviewFlag.FIX} 335"
    )


def test_a_code_review_can_leave_its_findings_unapplied_at_another_effort():
    """
    Each argument is a field of its own, changed without touching the others.
    """
    review = CodeReviewInvocation(335, ReviewEffort.MEDIUM, applies_fixes=False)
    assert review.arguments == (ReviewEffort.MEDIUM, "335")


# %% the effort matching the session's


@pytest.mark.parametrize(
    ("session_effort", "review_effort"),
    [
        (ReviewEffort.LOW, ReviewEffort.MEDIUM),
        (ReviewEffort.MEDIUM, ReviewEffort.MEDIUM),
        (ReviewEffort.HIGH, ReviewEffort.HIGH),
        (ReviewEffort.EXTRA_HIGH, ReviewEffort.EXTRA_HIGH),
        (ReviewEffort.MAXIMUM, ReviewEffort.EXTRA_HIGH),
        ("a level no review knows", ReviewEffort.MEDIUM),
    ],
)
def test_a_review_matches_the_sessions_effort_within_its_bounds(
    monkeypatch, session_effort, review_effort
):
    """
    The review runs at the session's effort, raised to the lowest bound and lowered to
    the highest; a level the review does not know counts as the lowest.
    """
    monkeypatch.setenv(ClaudeCodeVariable.EFFORT, session_effort)
    assert ReviewEffortBounds().matching_session() == review_effort


def test_a_session_reporting_no_effort_is_reviewed_at_the_lowest_bound(monkeypatch):
    """
    Without a reported effort, the review runs at the lowest bound.
    """
    monkeypatch.delenv(ClaudeCodeVariable.EFFORT, raising=False)
    bounds = ReviewEffortBounds()
    assert bounds.matching_session() == bounds.lowest


def test_a_raised_highest_bound_lets_the_review_match_the_sessions_maximum(
    monkeypatch,
):
    """
    Bounds reaching :attr:`ReviewEffort.MAXIMUM` review a session at that effort at it.
    """
    monkeypatch.setenv(ClaudeCodeVariable.EFFORT, ReviewEffort.MAXIMUM)
    bounds = ReviewEffortBounds(highest=ReviewEffort.MAXIMUM)
    assert bounds.matching_session() == ReviewEffort.MAXIMUM
