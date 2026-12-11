"""
Tests for :mod:`basstler.plan.save_staging`: preparing a plan's save in a checkout of
the notes branch.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from basstler.github.client import HttpMethod
from basstler.github.exceptions import GitHubUnreachableError
from basstler.github.pull_request_source import PullRequestSource
from basstler.github.repository import Repository
from basstler.locations import ProjectLocation
from basstler.plan.deferred_dependencies import DeferredDependencyReport
from basstler.plan.exceptions import PlanValidationError
from basstler.plan.manifest_tools import BranchIndex
from basstler.plan.model import ItemStatus, ManifestKey, PlanDocument, PlanManifest
from basstler.plan.save_staging import PlanSave
from basstler.plan.size_limits import StagedPlan
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.plan.deferred_plans import (
    DeferredDependencyPlan,
    deferred_dependency_plan_directory,
)
from basstler_testing.plan_dataset import LandedItemsPlan
from basstler_testing.recorded_pull_requests import (
    MERGED,
    RecordedPullRequestSource,
    UnreachablePullRequestSource,
)

# %% a save of the dataset plan


@pytest.fixture
def plan() -> LandedItemsPlan:
    """
    :return: The plan with one landed item, one in progress and one not started.
    """
    return LandedItemsPlan.read()


def save_of(
    plan_manifest: PlanManifest,
    directory: Path,
    pull_request_source: PullRequestSource,
    origin_url: str | None = None,
) -> PlanSave:
    """
    :param plan_manifest: The plan as the session wrote it, saved for the first time.
    :param directory: An empty directory to hold the save's plan versions and checkout.
    :param pull_request_source: Where the save reads which items' pull requests merged.
    :param origin_url: The saving checkout's origin, the plan's own repository if
        ``None``.
    :return: The save of that plan into an empty checkout of the notes branch.
    """
    session = directory / "session"
    session.mkdir()
    plan_manifest.write(session / PlanDocument.MANIFEST)
    shutil.copyfile(
        DatasetLocation.ROADMAP_OF_STANDING_RULES, session / PlanDocument.ROADMAP
    )
    read = directory / "read"
    read.mkdir()
    notes_checkout = directory / "notes"
    notes_checkout.mkdir()
    return PlanSave(
        plan_identifier=plan_manifest.identifier,
        read=read,
        session=session,
        notes_checkout=notes_checkout,
        origin_url=origin_url or plan_manifest.default_repository.clone_url,
        pull_request_source=pull_request_source,
    )


def saved_manifest(save: PlanSave) -> Path:
    """
    :return: Where *save* writes its plan's manifest in the notes checkout.
    """
    return save.notes_checkout / PlanDocument.MANIFEST.path_within_notes_branch(
        save.plan_identifier
    )


# %% staging the plan


def test_a_save_writes_the_plan_without_its_landed_items(
    plan: LandedItemsPlan, tmp_path: Path
):
    """
    A save writes the merged plan into the notes checkout, its landed items pruned.
    """
    save = save_of(plan.manifest, tmp_path, RecordedPullRequestSource())

    staged = save.stage()

    assert staged == StagedPlan.SAVED
    assert PlanManifest.from_file(saved_manifest(save)) == (
        plan.manifest.without_landed_items()
    )


def test_a_save_rewrites_the_branch_index(plan: LandedItemsPlan, tmp_path: Path):
    """
    A save rewrites the branch index from the plans the checkout holds after it.
    """
    save = save_of(plan.manifest, tmp_path, RecordedPullRequestSource())

    save.stage()

    index = BranchIndex(
        save.notes_checkout, ProjectLocation.PLANS, PlanDocument.MANIFEST
    )
    assert TextFile(save.notes_checkout / ProjectLocation.PLAN_BRANCH_INDEX).read() == (
        index.render()
    )


def test_a_save_drops_an_item_whose_pull_request_merged(
    plan: LandedItemsPlan, tmp_path: Path
):
    """
    An item whose pull request merged is recorded done, so the save prunes it.
    """
    merged_reference = plan.pull_request_of_item_with_status(ItemStatus.IN_PROGRESS)
    save = save_of(
        plan.manifest,
        tmp_path,
        RecordedPullRequestSource(records={merged_reference: MERGED}),
    )

    save.stage()

    merged_item = plan.item_with_status(ItemStatus.IN_PROGRESS)
    assert PlanManifest.from_file(saved_manifest(save)) == (
        plan.manifest.with_items_done({merged_item.identifier}).without_landed_items()
    )


def test_a_save_goes_ahead_when_github_cannot_be_read(
    plan: LandedItemsPlan, tmp_path: Path
):
    """
    A save GitHub does not answer is still written, without recording merged items.
    """
    failure = GitHubUnreachableError(HttpMethod.GET, "repos/owner/repo/pulls", "down")
    save = save_of(plan.manifest, tmp_path, UnreachablePullRequestSource(failure))

    staged = save.stage()

    assert staged == StagedPlan.SAVED
    assert PlanManifest.from_file(saved_manifest(save)) == (
        plan.manifest.without_landed_items()
    )


def test_a_save_of_a_plan_whose_items_all_merged_removes_it(
    plan: LandedItemsPlan, tmp_path: Path
):
    """
    A plan whose every item merged is removed from the checkout instead of written.
    """
    plan_of_pull_requests = PlanManifest(
        {
            **plan.manifest.content,
            ManifestKey.ITEMS.key: [
                item.content
                for item in plan.manifest.items
                if item.pull_request_number is not None
            ],
        }
    )
    merged_reference = plan.pull_request_of_item_with_status(ItemStatus.IN_PROGRESS)
    save = save_of(
        plan_of_pull_requests,
        tmp_path,
        RecordedPullRequestSource(records={merged_reference: MERGED}),
    )

    staged = save.stage()

    assert staged == StagedPlan.REMOVED
    assert not saved_manifest(save).exists()


def test_a_save_from_a_checkout_of_another_repository_writes_nothing(
    plan: LandedItemsPlan, tmp_path: Path
):
    """
    A plan saved from a checkout of another repository is refused before anything is
    written.
    """
    another_repository = Repository.parse("someone-else/another-project")
    save = save_of(
        plan.manifest,
        tmp_path,
        RecordedPullRequestSource(),
        origin_url=another_repository.clone_url,
    )

    with pytest.raises(PlanValidationError):
        save.stage()

    assert not saved_manifest(save).exists()


# %% the items left depending on a deferred item


def test_a_save_reports_the_items_left_depending_on_a_deferred_item(tmp_path: Path):
    """
    The report reads the saved plan and the other plans as the checkout holds them.
    """
    deferring = DeferredDependencyPlan.DEFERRING
    waiting = DeferredDependencyPlan.WAITING
    save = save_of(
        PlanManifest.from_file(deferring.manifest),
        tmp_path,
        RecordedPullRequestSource(),
    )
    waiting_destination = save.plans_directory / waiting / PlanDocument.MANIFEST
    waiting_destination.parent.mkdir(parents=True)
    shutil.copyfile(waiting.manifest, waiting_destination)

    save.stage()

    assert save.deferred_dependency_report.deferred_dependencies == (
        DeferredDependencyReport(
            deferring.plan, deferred_dependency_plan_directory()
        ).deferred_dependencies
    )
