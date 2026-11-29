"""
The code review a plan item's kickoff ends with: opening the item's work records the
review owed, and the turn's end asks for it once the work is pushed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.json_model import ValidatedJSONModel
from basstler.playbook.built_in_skill import CodeReviewInvocation
from basstler.playbook.turn_end import ContinuedTurn, TurnEndPhase, TurnEndStep
from basstler.plan.locations import PlanStateLocation
from basstler.text_file import TextFile

# %% the owed reviews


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

    remote: str
    """
    The remote both branches are published to.
    """

    pull_request_number: int
    """
    The item's pull request, which the review is run on.
    """

    @property
    def base_reference(self) -> str:
        """
        The base branch as this checkout last fetched it from :attr:`remote`.
        """
        return f"{self.remote}/{self.base_branch}"

    @property
    def request(self) -> str:
        """
        What Claude is told to do when the turn that finished the work ends.
        """
        review = CodeReviewInvocation(self.pull_request_number)
        return (
            f"The kickoff of {self.branch} is pushed and ends with its code review: run "
            f"the {review.skill.skill_name} skill with the arguments "
            f"`{review.argument_text}` ({review.command_line}). Then commit its fixes "
            "in the user's identity, push them, update the PR-progress note and report."
        )


@dataclass(frozen=True)
class OwedReviewLedger:
    """
    The owed reviews of the repository a checkout belongs to, one file per branch,
    shared by its worktrees.
    """

    git: GitCommandRunner
    """
    The checkout whose repository keeps the ledger.
    """

    def path_for(self, branch: str) -> Path:
        """
        :return: The file recording the review *branch* owes.
        """
        directory = self.git.repository_state_path(PlanStateLocation.OWED_REVIEWS)
        return directory / f"{branch}.json"

    def owe(self, review: OwedReview) -> None:
        """
        Record *review* as owed, replacing what its branch owed before.
        """
        path = self.path_for(review.branch)
        path.parent.mkdir(parents=True, exist_ok=True)
        TextFile(path).write(json.dumps(review.to_json()))

    def owed_by(self, branch: str) -> OwedReview | None:
        """
        :return: The review *branch* owes, ``None`` when it owes none.
        """
        path = self.path_for(branch)
        if not path.is_file():
            return None
        return OwedReview.from_json(json.loads(TextFile(path).read()))

    def settle(self, branch: str) -> None:
        """
        Record that *branch* no longer owes a review.
        """
        self.path_for(branch).unlink(missing_ok=True)


# %% the turn's end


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
        if not branch:
            return None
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
        if self.git.commit_or_none(owed.base_reference) is None:
            return False
        return bool(
            self.git.run("diff", "--name-only", f"{owed.base_reference}...HEAD")
        )


@dataclass(frozen=True)
class KickoffReviewStep(TurnEndStep):
    """
    Asks for the checked-out branch's closing code review at the turn's end it is due.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.CHANGE_THE_WORK

    def run(self, project_root: Path) -> ContinuedTurn | None:
        due = KickoffEnd(GitCommandRunner(project_root)).settle_due_review()
        return None if due is None else ContinuedTurn(due.request)
