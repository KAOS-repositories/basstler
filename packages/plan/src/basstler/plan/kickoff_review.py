"""
The code review a plan item's kickoff ends with: owed once the work is opened, handed
out once it is pushed, and holding the later turn-end steps until its fixes are pushed.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.plan.kickoff_review
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path

from cyclopts import App

from basstler.class_property import classproperty
from basstler.exit_codes import StackExitCode
from basstler.git.commands import GitCommandRunner
from basstler.json_model import ValidatedJSONModel
from basstler.playbook.built_in_skill import (
    CodeReviewInvocation,
    ReviewEffort,
    ReviewEffortBounds,
)
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndingTurn,
    LaterStepsHeld,
    TurnEndPhase,
    TurnEndStep,
)
from basstler.plan.locations import PlanStateLocation
from basstler.playbook.playbook import PlaybookFile
from basstler.playbook.transcript import SessionTranscript
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

# %% the owed reviews


class ReviewStage(StrEnum):
    """
    How far an owed review has got, in the order it gets there.
    """

    OWED = "owed"
    """
    The work is still being done; the review is asked for once it is pushed.
    """

    HANDED_OUT = "handed-out"
    """
    The session read the review from :meth:`KickoffEnd.hand_out`; the turn's end checks
    its transcript for the review's run.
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

    effort: ReviewEffort = ReviewEffort.MEDIUM
    """
    How thoroughly the review runs: the session's effort when it was last handed out or
    asked for.
    """

    @property
    def base_reference(self) -> str:
        """
        The base branch as this checkout last fetched it from :attr:`remote`.
        """
        return f"{self.remote}/{self.base_branch}"

    @property
    def review_invocation(self) -> CodeReviewInvocation:
        """
        The code review the branch owes, on its pull request.
        """
        return CodeReviewInvocation(self.pull_request_number, self.effort)

    @property
    def review_request(self) -> str:
        """
        What Claude is told to do when the turn that finished the work ends.
        """
        review = self.review_invocation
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

    review_efforts: ReviewEffortBounds
    """
    The efforts the review is asked for at, matched to the session's within them.
    """

    def answer(self, turn: EndingTurn) -> ContinuedTurn | LaterStepsHeld | None:
        """
        Move the checked-out branch's owed review on by what *turn* and the checkout
        show, each request made once.

        :param turn: The turn that is ending.
        :return: The request keeping the turn going; :class:`LaterStepsHeld` while the
            review or its fixes are unfinished; ``None`` when no review holds the turn.
        """
        owed = self.owed_review()
        if owed is None:
            return None
        ledger = OwedReviewLedger(self.git)
        if owed.stage is ReviewStage.OWED and not self.is_ready_for_review(owed):
            return None
        if owed.stage is ReviewStage.OWED or (
            owed.stage is ReviewStage.HANDED_OUT
            and not SessionTranscript(turn.transcript_path).ran(owed.review_invocation)
        ):
            requested = replace(
                owed,
                stage=ReviewStage.REQUESTED,
                effort=self.review_efforts.matching_session(),
            )
            ledger.owe(requested)
            return ContinuedTurn(requested.review_request)
        if turn.awaits_subagent:
            return LaterStepsHeld()
        if self.is_published():
            ledger.settle(owed.branch)
            return None
        if owed.stage is ReviewStage.FIXES_PUSH_REQUESTED:
            return LaterStepsHeld()
        ledger.owe(replace(owed, stage=ReviewStage.FIXES_PUSH_REQUESTED))
        return ContinuedTurn(owed.fixes_push_request)

    def hand_out(self) -> str | None:
        """
        Hand the checked-out branch's owed review to the session once its work is pushed
        beyond its base; the turn's end asks for it only if the transcript shows no run.

        :return: What the session is told to do, ``None`` when no review is to be handed
            out now.
        """
        owed = self.owed_review()
        if owed is None or owed.stage is not ReviewStage.OWED:
            return None
        if not self.is_ready_for_review(owed):
            return None
        handed_out = replace(
            owed,
            stage=ReviewStage.HANDED_OUT,
            effort=self.review_efforts.matching_session(),
        )
        OwedReviewLedger(self.git).owe(handed_out)
        return handed_out.review_request

    def is_ready_for_review(self, owed: OwedReview) -> bool:
        """
        :param owed: The checked-out branch's owed review.
        :return: Whether its work is pushed and changes something beyond its base.
        """
        return self.is_published() and self.differs_from_base(owed)

    def owed_review(self) -> OwedReview | None:
        """
        :return: The review the checked-out branch owes, ``None`` when it owes none or
            no branch is checked out.
        """
        branch = self.git.checked_out_branch()
        return OwedReviewLedger(self.git).owed_by(branch) if branch else None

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

    review_efforts: ReviewEffortBounds = field(default_factory=ReviewEffortBounds)
    """
    The efforts the review is asked for at, matched to the session's within them.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.CHANGE_THE_WORK

    def kickoff_end(self, project_root: Path) -> KickoffEnd:
        """
        :param project_root: The checkout the session works in.
        :return: The end of its kickoff, asking for the review at this step's efforts.
        """
        return KickoffEnd(GitCommandRunner(project_root), self.review_efforts)

    def run(
        self, project_root: Path, turn: EndingTurn
    ) -> ContinuedTurn | LaterStepsHeld | None:
        return self.kickoff_end(project_root).answer(turn)


# %% the command line

app = App(help=__doc__)
"""
The command a session runs right after pushing its kickoff's work.
"""


@app.default
def request_review() -> StackExitCode:
    """
    Print the code review the checked-out branch's kickoff owes, at the efforts of the
    project playbook's kickoff review, recording it as requested, or that none is to be
    handed out now.

    :return: :attr:`StackExitCode.SUCCESS`.
    """
    project_root = Path.cwd()
    steps = PlaybookFile(project_root).read().components_of(KickoffReviewStep)
    request = steps[0].kickoff_end(project_root).hand_out() if steps else None
    logger.info(
        request
        or "No code review to hand out: the project's playbook has no kickoff review, "
        "the branch owes none, its work is not yet pushed beyond its base, or its "
        "review was already handed out."
    )
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    app()
