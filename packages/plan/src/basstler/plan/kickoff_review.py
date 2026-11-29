"""
The code review a plan item's kickoff ends with: opening the item's work records the
review owed, the turn's end asks for it once the work is pushed, and the steps after it
wait until the review has finished and its fixes are pushed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.json_model import ValidatedJSONModel
from basstler.playbook.built_in_skill import CodeReviewInvocation
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndingTurn,
    LaterStepsHeld,
    TurnEndPhase,
    TurnEndStep,
)
from basstler.plan.locations import PlanStateLocation
from basstler.text_file import TextFile

# %% the owed reviews


class ReviewStage(StrEnum):
    """
    How far an owed review has got, in the order it gets there.
    """

    OWED = "owed"
    """
    The work is still being done; the review is asked for once it is pushed.
    """

    REQUESTED = "requested"
    """
    Claude was asked to run the review, which may still be running in the background.
    """

    FIXES_PUSH_REQUESTED = "fixes-push-requested"
    """
    The review finished with its fixes unpushed, and Claude was asked to push them.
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

    remote: str
    """
    The remote both branches are published to.
    """

    pull_request_number: int
    """
    The item's pull request, which the review is run on.
    """

    stage: ReviewStage = ReviewStage.OWED
    """
    How far the review has got.
    """

    @property
    def base_reference(self) -> str:
        """
        The base branch as this checkout last fetched it from :attr:`remote`.
        """
        return f"{self.remote}/{self.base_branch}"

    @property
    def review_request(self) -> str:
        """
        What Claude is told to do when the turn that finished the work ends.
        """
        review = CodeReviewInvocation(self.pull_request_number)
        return (
            f"The kickoff of {self.branch} is pushed and ends with its code review: run "
            f"the {review.skill.skill_name} skill with the arguments "
            f"`{review.argument_text}` ({review.command_line}). Once it has finished, "
            "commit its fixes in the user's identity, push them, update the "
            "PR-progress note and report."
        )

    @property
    def fixes_push_request(self) -> str:
        """
        What Claude is told to do when the review finished with its fixes unpushed.
        """
        return (
            f"The code review of {self.branch} has finished, but its fixes are not "
            "pushed: commit them in the user's identity, push them and update the "
            "PR-progress note."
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
    The checked-out branch of a checkout, and how far its kickoff's review has got.
    """

    git: GitCommandRunner
    """
    The checkout the session works in.
    """

    def answer(self, turn: EndingTurn) -> ContinuedTurn | LaterStepsHeld | None:
        """
        Move the checked-out branch's owed review on by what *turn* and the checkout
        show, each request made once.

        :param turn: The turn that is ending.
        :return: The request keeping the turn going; :class:`LaterStepsHeld` while the
            review or its fixes are unfinished; ``None`` when no review holds the turn.
        """
        branch = self.git.checked_out_branch()
        ledger = OwedReviewLedger(self.git)
        owed = ledger.owed_by(branch) if branch else None
        if owed is None:
            return None
        if owed.stage is ReviewStage.OWED:
            if not (self.is_published() and self.differs_from_base(owed)):
                return None
            ledger.owe(replace(owed, stage=ReviewStage.REQUESTED))
            return ContinuedTurn(owed.review_request)
        if turn.awaits_subagent:
            return LaterStepsHeld()
        if self.is_published():
            ledger.settle(branch)
            return None
        if owed.stage is ReviewStage.FIXES_PUSH_REQUESTED:
            return LaterStepsHeld()
        ledger.owe(replace(owed, stage=ReviewStage.FIXES_PUSH_REQUESTED))
        return ContinuedTurn(owed.fixes_push_request)

    def is_published(self) -> bool:
        """
        :return: Whether every change to a tracked file is committed and pushed.
        """
        if self.git.run("status", "--porcelain", "--untracked-files=no"):
            return False
        return self.git.commit_or_none("@{upstream}") == self.git.commit_at("HEAD")

    def differs_from_base(self, owed: OwedReview) -> bool:
        """
        :return: Whether the branch of *owed* has changes beyond its published base;
            ``False`` while the checkout has no copy of that base.
        """
        if self.git.commit_or_none(owed.base_reference) is None:
            return False
        return bool(
            self.git.run("diff", "--name-only", f"{owed.base_reference}...HEAD")
        )


@dataclass(frozen=True)
class KickoffReviewStep(TurnEndStep):
    """
    Asks for the checked-out branch's closing code review, and holds the later steps
    until it has finished and its fixes are pushed.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.CHANGE_THE_WORK

    def run(
        self, project_root: Path, turn: EndingTurn
    ) -> ContinuedTurn | LaterStepsHeld | None:
        return KickoffEnd(GitCommandRunner(project_root)).answer(turn)
