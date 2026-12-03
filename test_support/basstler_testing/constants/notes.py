"""
Branch names and CLAUDE.local.md sections the personal-notes suites share.
"""

from __future__ import annotations

from enum import StrEnum

from basstler.regular_expression import (
    CharacterSet,
    HtmlComment,
    RegularExpression,
    Separator,
    Wildcard,
)
from basstler.shell_configuration import PersonalNotesSetting


class ScratchBranch(StrEnum):
    """
    The branches a scratch repository is given besides a stack's own.
    """

    PERSONAL_NOTES = PersonalNotesSetting.BRANCH.default
    """
    The personal-notes branch name the hooks resolve to by default.
    """

    WORK = "some-work-branch"
    """
    The throwaway branch a scratch repository is left checked out on.
    """

    INITIAL = "master"
    """
    The branch a scratch repository starts on, git's own default, named so a machine
    whose git defaults to another, as Git for Windows does, starts on it too.
    """


class SectionGroup(StrEnum):
    """
    The part of a marked section read back from its match.
    """

    CONTENT = "content"
    """
    What lies between the section's markers.
    """


class ClaudeLocalSection(StrEnum):
    """
    The marked sections the shell hooks write into, and read back out of,
    :attr:`PersonalNotesPath.LOCAL_INSTRUCTIONS`.
    """

    SESSION_RULES = "SESSION-RULES"
    """
    The rules every session using basstler's skills follows.
    """

    PERSONAL_NOTES = "PERSONAL-NOTES"
    """
    The personal notes, as loaded from the notes branch.
    """

    PULL_REQUEST_PROGRESS = "PR-PROGRESS"
    """
    The current branch's pull request progress notes.
    """

    PLAN_ITEM = "PLAN-ITEM"
    """
    The plan item the current branch is tracked by.
    """

    PLAN_MANIFEST = "PLAN-MANIFEST"
    """
    A plan's manifest, as edited for :file:`save-plan.sh`.
    """

    PLAN_ROADMAP = "PLAN-ROADMAP"
    """
    A plan's roadmap, as edited for :file:`save-plan.sh`.
    """

    def around(self, content: str, label: str | None = None) -> str:
        """
        :param content: The section's content, ending in a newline.
        :param label: What the opening marker names after its colon, if anything.
        :return: *content* between this section's markers.
        """
        opening = self if label is None else f"{self}: {label}"
        return (
            f"{self.comment('BEGIN-' + opening)}\n"
            f"{content}{self.comment('END-' + self)}\n"
        )

    @staticmethod
    def comment(text: str) -> str:
        """
        :param text: What the comment says.
        :return: The HTML comment saying it.
        """
        return f"<!-- {text} -->"

    def within(self, text: str) -> str:
        """
        :param text: A document holding this section once.
        :return: The section's content, without its markers.
        """
        label = RegularExpression.sequence(
            ": ",
            CharacterSet.any_except(">").zero_or_more(),
        )
        pattern = RegularExpression.sequence(
            HtmlComment(f" BEGIN-{self}", label.optional(), " "),
            Separator.LINE_BREAK,
            Wildcard.ANY_CHARACTER.zero_or_more(shortest=True).captured_as(
                SectionGroup.CONTENT
            ),
            HtmlComment(f" END-{self} "),
        )
        return pattern.compiled().search(text)[SectionGroup.CONTENT]


class ProgressBranch(StrEnum):
    """
    The branches progress notes are kept for in the pruning suites, each standing for
    one state its pull request can be in.

    The ones with a pull request are those
    :attr:`DatasetLocation.PULL_REQUESTS_BY_BRANCH` records.
    """

    OPEN = "open-work"
    """
    Its pull request is open.
    """

    REOPENED = "reopened-work"
    """
    One pull request of it was closed, and a later one is open.
    """

    MERGED = "merged-work"
    """
    Its pull request merged.
    """

    UNOPENED = "unopened-work"
    """
    It has no pull request yet.
    """

    UNPUSHED = "claude/unpushed-work"
    """
    It has no pull request and is not on the remote yet.
    """
