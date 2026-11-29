"""
The code review a plan item's kickoff ends with: opening the item's work records the
review owed, and the hook Claude Code runs when a turn ends asks for it once the work is
pushed.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.plan.kickoff_review
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from cyclopts import App

from basstler.exit_codes import StackExitCode
from basstler.git.commands import GitCommandRunner
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ClaudeCodeVariable
from basstler.plan.locations import PlanStateLocation
from basstler.text_file import TextFile

# %% the owed reviews


class CodeReviewInvocation(StrEnum):
    """
    The parts of the code-review skill's invocation the kickoff ends with.
    """

    SKILL = "code-review"
    """
    The skill reviewing a pull request's diff.
    """

    ARGUMENTS = "high --fix"
    """
    Its effort level, and the flag that applies its findings to the working tree.
    """


class OwedReview(ValidatedJSONModel):
    """
    A kicked-off branch whose pull request is owed its closing code review.
    """

    branch: str
    """
    The branch the item is developed on.
    """

    base_branch: str
    """
    The branch it was created from, which its pull request targets.
    """

    pull_request_number: int
    """
    The item's pull request, which the review is run on.
    """

    @property
    def request(self) -> str:
        """
        What Claude is told to do when the turn that finished the work ends.
        """
        arguments = f"{CodeReviewInvocation.ARGUMENTS} {self.pull_request_number}"
        return (
            f"The kickoff of {self.branch} is pushed and ends with its code review: run "
            f"the {CodeReviewInvocation.SKILL} skill with the arguments `{arguments}` "
            f"(/{CodeReviewInvocation.SKILL} {arguments}). Then commit its fixes in the "
            "user's identity, push them, update the PR-progress note and report."
        )


class OwedReviews(ValidatedJSONModel):
    """
    The file of every branch of a repository whose closing review is still owed.
    """

    reviews: tuple[OwedReview, ...] = ()
    """
    The owed reviews, at most one per branch.
    """


@dataclass(frozen=True)
class OwedReviewLedger:
    """
    The owed reviews of the repository a checkout belongs to, shared by its worktrees.
    """

    git: GitCommandRunner
    """
    The checkout whose repository keeps the ledger.
    """

    @property
    def path(self) -> Path:
        """
        The file the ledger is kept in.
        """
        return self.git.repository_state_path(PlanStateLocation.OWED_REVIEWS)

    def read(self) -> OwedReviews:
        """
        :return: The reviews owed, none when the file was never written.
        """
        if not self.path.exists():
            return OwedReviews()
        return OwedReviews.from_json(json.loads(TextFile(self.path).read()))

    def owe(self, review: OwedReview) -> None:
        """
        Record *review* as owed, replacing what its branch owed before.
        """
        self.write((*self.others_than(review.branch), review))

    def owed_by(self, branch: str) -> OwedReview | None:
        """
        :return: The review *branch* owes, ``None`` when it owes none.
        """
        return next(
            (review for review in self.read().reviews if review.branch == branch), None
        )

    def settle(self, branch: str) -> None:
        """
        Record that *branch* no longer owes a review.
        """
        self.write(self.others_than(branch))

    def others_than(self, branch: str) -> tuple[OwedReview, ...]:
        """
        :return: The reviews owed by every branch but *branch*.
        """
        return tuple(
            review for review in self.read().reviews if review.branch != branch
        )

    def write(self, reviews: tuple[OwedReview, ...]) -> None:
        """
        Replace the ledger by *reviews*.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        TextFile(self.path).write(json.dumps(OwedReviews(reviews).to_json()))


# %% the turn's end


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
    What the hook prints to keep the turn going.
    """

    reason: str
    """
    What Claude does next.
    """

    decision: Literal[TurnEndDecision.BLOCK] = TurnEndDecision.BLOCK
    """
    That the turn does not end.
    """


@dataclass(frozen=True)
class KickoffEnd:
    """
    The checked-out branch of a checkout, and whether its kickoff's work is finished.
    """

    git: GitCommandRunner
    """
    The checkout the session works in.
    """

    def settle_due_review(self) -> OwedReview | None:
        """
        Settle the checked-out branch's owed review once its work is finished: it
        differs from its base, and every change to a tracked file is committed and
        pushed.

        :return: The review to ask for now, ``None`` when none is owed or due yet.
        """
        branch = self.git.checked_out_branch()
        ledger = OwedReviewLedger(self.git)
        owed = ledger.owed_by(branch)
        if owed is None or not self.is_finished(owed):
            return None
        ledger.settle(branch)
        return owed

    def is_finished(self, owed: OwedReview) -> bool:
        """
        :return: Whether the branch of *owed* has changes beyond its base, none of
            them left uncommitted or unpushed; ``False`` while its base names no commit.
        """
        if self.git.run("status", "--porcelain", "--untracked-files=no"):
            return False
        if self.git.commit_or_none("@{upstream}") != self.git.commit_at("HEAD"):
            return False
        if self.git.commit_or_none(owed.base_branch) is None:
            return False
        return bool(self.git.run("diff", "--name-only", f"{owed.base_branch}...HEAD"))


# %% the command line

app = App(help=__doc__)
"""
The command, run with the project root as its working directory.
"""


@app.default
def ask_for_due_review() -> StackExitCode:
    """
    Keep the turn going with the request for the checked-out branch's closing code
    review when it is due, and print nothing otherwise.

    :return: :attr:`StackExitCode.SUCCESS`, also when nothing is printed.
    """
    project_root = Path(
        os.environ.get(ClaudeCodeVariable.PROJECT_DIRECTORY, Path.cwd())
    )
    due = KickoffEnd(GitCommandRunner(project_root)).settle_due_review()
    if due is not None:
        sys.stdout.write(json.dumps(ContinuedTurn(due.request).to_json()))
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    app()
