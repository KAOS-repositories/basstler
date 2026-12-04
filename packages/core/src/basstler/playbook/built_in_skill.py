"""
The skills Claude Code ships itself, which a playbook runs but never writes, and their
invocations.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from basstler.class_property import classproperty
from basstler.playbook.skill import SessionSkill, SkillInvocation

# %% skills


class BuiltInSkill(SessionSkill):
    """
    A skill Claude Code provides, as opposed to a :class:`~basstler.playbook.skill.Skill`
    a playbook ships.
    """


class CodeReviewSkill(BuiltInSkill):
    """
    Claude Code's ``/code-review``, which reviews a diff or a pull request for bugs.
    """


# %% the code review's invocation


class ReviewEffort(StrEnum):
    """
    How thoroughly ``/code-review`` reviews, from few confident findings to many.
    """

    LOW = "low"
    """
    Only the findings it is most confident of.
    """

    MEDIUM = "medium"
    """
    A balance of confidence and coverage.
    """

    HIGH = "high"
    """
    Many findings, some less certain.
    """

    EXTRA_HIGH = "xhigh"
    """
    More findings than :attr:`HIGH`, at a higher cost.
    """

    MAXIMUM = "max"
    """
    Every finding it can make, with many reviewer subagents; only when asked for.
    """


class CodeReviewFlag(StrEnum):
    """
    The flags of ``/code-review`` an invocation sets.
    """

    FIX = "--fix"
    """
    Apply the findings to the working tree once the review is done.
    """


@dataclass(frozen=True)
class CodeReviewInvocation(SkillInvocation):
    """
    A run of ``/code-review`` on one pull request.
    """

    pull_request_number: int
    """
    The pull request reviewed.
    """

    effort: ReviewEffort = ReviewEffort.MEDIUM
    """
    How thoroughly it is reviewed.
    """

    applies_fixes: bool = True
    """
    Whether the findings are applied to the working tree.
    """

    @classproperty
    def skill(cls) -> type[CodeReviewSkill]:
        return CodeReviewSkill

    @property
    def arguments(self) -> tuple[str, ...]:
        fix = (CodeReviewFlag.FIX,) if self.applies_fixes else ()
        return (self.effort, *fix, str(self.pull_request_number))
