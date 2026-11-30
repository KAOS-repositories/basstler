"""
Tests for :mod:`basstler.playbook.built_in_skill`: the skills Claude Code ships and how
a playbook invokes them.
"""

from __future__ import annotations

from basstler.playbook.built_in_skill import (
    CodeReviewFlag,
    CodeReviewInvocation,
    CodeReviewSkill,
    ReviewEffort,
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
