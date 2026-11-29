"""
Tests for :mod:`basstler.plan.kickoff_review`: the code review a kickoff's opening records
as owed, and the turn end that asks for it once the work is pushed.
"""

from __future__ import annotations

import pytest

from basstler.plan.item_bootstrap.opening import WorkOpener
from basstler.plan.kickoff_review import (
    KickoffEnd,
    KickoffReviewStep,
    OwedReview,
    OwedReviewLedger,
)
from basstler.playbook.built_in_skill import CodeReviewInvocation
from basstler.playbook.playbook import DefaultPlaybook
from basstler.playbook.turn_end import TurnEnd
from basstler.review_triage.stop_hook import MarkViewedStep

from basstler_testing.constants.notes import ScratchBranch
from basstler_testing.scratch_repository import ScratchRepository
from .bootstrap_scenario import (
    NEW_BRANCH,
    RecordingPullRequestOpener,
    open_request,
)

# %% fixtures

PULL_REQUEST_NUMBER = 143
"""
The number the opened item's pull request is given.
"""


@pytest.fixture
def opened_repository(bootstrap_repository: ScratchRepository) -> ScratchRepository:
    """
    :return: The scratch repository with the item's work opened on :data:`NEW_BRANCH`,
        from a base it has published.
    """
    opener = WorkOpener(bootstrap_repository.project_root)
    bootstrap_repository.run_git("push", "--quiet", opener.remote, ScratchBranch.WORK)
    opener.open(
        open_request(),
        pull_request_opener=RecordingPullRequestOpener(number=PULL_REQUEST_NUMBER),
    )
    return bootstrap_repository


@pytest.fixture
def ledger(opened_repository: ScratchRepository) -> OwedReviewLedger:
    """
    :return: The owed reviews of the opened repository.
    """
    return OwedReviewLedger(opened_repository.git)


@pytest.fixture
def kickoff_end(opened_repository: ScratchRepository) -> KickoffEnd:
    """
    :return: The end of the opened item's kickoff, in the checkout it was opened in.
    """
    return KickoffEnd(opened_repository.git)


def commit_work(repository: ScratchRepository) -> None:
    """
    Commit a change to the checked-out branch, without pushing it.
    """
    repository.write("implementation.txt", "the item's work")
    repository.commit_everything("Implement the item")


def push_work(repository: ScratchRepository) -> None:
    """
    Push the checked-out branch to its upstream.
    """
    repository.run_git("push", "--quiet")


def owed_review(
    repository: ScratchRepository, pull_request_number: int = PULL_REQUEST_NUMBER
) -> OwedReview:
    """
    :param repository: The checkout the item's work was opened in.
    :return: The review the opened item's branch owes on *pull_request_number*.
    """
    return OwedReview(
        NEW_BRANCH,
        ScratchBranch.WORK,
        WorkOpener(repository.project_root).remote,
        pull_request_number,
    )


def advance_published_base(repository: ScratchRepository) -> None:
    """
    Publish a commit on the base that the checkout's own copy of the base lacks.
    """
    repository.run_git("switch", "--quiet", ScratchBranch.WORK)
    repository.write("upstream.txt", "work merged into the base meanwhile")
    repository.commit_everything("Land other work")
    remote = WorkOpener(repository.project_root).remote
    repository.run_git("push", "--quiet", remote, ScratchBranch.WORK)
    repository.run_git("reset", "--quiet", "--hard", "HEAD~1")
    repository.run_git("switch", "--quiet", NEW_BRANCH)


# %% what opening records


def test_opening_records_the_review_its_pull_request_is_owed(
    opened_repository: ScratchRepository, ledger: OwedReviewLedger
):
    """
    Opening the work records its branch, base and pull request as owing a review.
    """
    assert ledger.owed_by(NEW_BRANCH) == owed_review(opened_repository)


def test_owing_again_replaces_what_the_branch_owed(
    opened_repository: ScratchRepository, ledger: OwedReviewLedger
):
    """
    A branch owes at most one review, the one recorded last.
    """
    reopened = owed_review(opened_repository, PULL_REQUEST_NUMBER + 1)
    ledger.owe(reopened)
    assert ledger.owed_by(NEW_BRANCH) == reopened


# %% when the review is due


def test_the_pushed_bootstrap_alone_is_not_yet_due(kickoff_end: KickoffEnd):
    """
    The empty bootstrap commit has nothing to review yet.
    """
    assert kickoff_end.settle_due_review() is None


def test_pushed_work_is_due_its_review(
    opened_repository: ScratchRepository, ledger: OwedReviewLedger
):
    """
    Work committed and pushed beyond the base is due its owed review.
    """
    owed = ledger.owed_by(NEW_BRANCH)
    commit_work(opened_repository)
    push_work(opened_repository)
    assert KickoffEnd(opened_repository.git).settle_due_review() == owed


def test_unpushed_work_is_not_yet_due(
    opened_repository: ScratchRepository, kickoff_end: KickoffEnd
):
    """
    Work committed but not pushed is not finished yet.
    """
    commit_work(opened_repository)
    assert kickoff_end.settle_due_review() is None


def test_uncommitted_work_is_not_yet_due(
    opened_repository: ScratchRepository, kickoff_end: KickoffEnd
):
    """
    A working tree with uncommitted changes is not finished yet.
    """
    commit_work(opened_repository)
    push_work(opened_repository)
    opened_repository.write("implementation.txt", "more work, not committed")
    assert kickoff_end.settle_due_review() is None


def test_untracked_files_do_not_hold_the_review_back(
    opened_repository: ScratchRepository,
    kickoff_end: KickoffEnd,
    ledger: OwedReviewLedger,
):
    """
    A file git does not track is no unfinished work of the item.
    """
    owed = ledger.owed_by(NEW_BRANCH)
    commit_work(opened_repository)
    push_work(opened_repository)
    opened_repository.write("scratch.txt", "left over from a run")
    assert kickoff_end.settle_due_review() == owed


def test_a_base_naming_no_commit_is_not_yet_due(
    opened_repository: ScratchRepository, kickoff_end: KickoffEnd
):
    """
    Once the published base is gone from the checkout, the work cannot be compared with
    it.
    """
    commit_work(opened_repository)
    push_work(opened_repository)
    opened_repository.run_git(
        "update-ref",
        "-d",
        f"refs/remotes/{owed_review(opened_repository).base_reference}",
    )
    assert kickoff_end.settle_due_review() is None


def test_a_published_base_merged_in_is_no_work_of_the_item(
    opened_repository: ScratchRepository, kickoff_end: KickoffEnd
):
    """
    Merging what landed on the base meanwhile, ahead of the checkout's own copy of the
    base, is not the item's work.
    """
    advance_published_base(opened_repository)
    opened_repository.run_git(
        "merge", "--quiet", "--no-edit", owed_review(opened_repository).base_reference
    )
    push_work(opened_repository)
    assert kickoff_end.settle_due_review() is None


def test_the_review_is_asked_for_once(
    opened_repository: ScratchRepository,
    kickoff_end: KickoffEnd,
    ledger: OwedReviewLedger,
):
    """
    The review asked for is settled, so the next turn end asks for nothing.
    """
    owed = ledger.owed_by(NEW_BRANCH)
    commit_work(opened_repository)
    push_work(opened_repository)
    asked = (kickoff_end.settle_due_review(), kickoff_end.settle_due_review())
    assert asked == (owed, None)


def test_another_branch_checked_out_is_due_nothing(
    opened_repository: ScratchRepository, kickoff_end: KickoffEnd
):
    """
    Only the checked-out branch's owed review is asked for.
    """
    commit_work(opened_repository)
    push_work(opened_repository)
    opened_repository.run_git("switch", "--quiet", "--create", "unrelated-work")
    assert kickoff_end.settle_due_review() is None


def test_a_review_not_yet_due_stays_owed(
    kickoff_end: KickoffEnd, ledger: OwedReviewLedger
):
    """
    A turn end before the work is finished leaves the review owed.
    """
    owed = ledger.owed_by(NEW_BRANCH)
    kickoff_end.settle_due_review()
    assert ledger.owed_by(NEW_BRANCH) == owed


# %% what the turn's end says


def test_the_request_names_the_code_review_of_the_pull_request(
    ledger: OwedReviewLedger,
):
    """
    The request runs the code-review skill on the item's pull request.
    """
    assert (
        CodeReviewInvocation(PULL_REQUEST_NUMBER).command_line
        in ledger.owed_by(NEW_BRANCH).request
    )


def test_the_review_is_asked_for_before_the_pushed_work_is_marked_viewed():
    """
    The default playbook ends a turn with the kickoff's review before the triage.
    """
    steps = TurnEnd(DefaultPlaybook()).ordered_steps
    assert steps.index(KickoffReviewStep()) < steps.index(MarkViewedStep())
