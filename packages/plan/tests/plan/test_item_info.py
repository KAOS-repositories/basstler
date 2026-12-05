"""
Tests for basstler.plan.item_info: describing what one plan item is about and how it
fits into its plan.
"""

from __future__ import annotations

import pytest

from basstler.locations import PluginLocation
from basstler.plan.dependencies import DependencyReference, PlanDirectory
from basstler.plan.item_info import (
    MISSING_PROBLEM,
    ItemInfo,
    ItemInfoExitCode,
    show_item_info,
)
from basstler.plan.model import (
    ItemNotTrackedError,
    ItemStatus,
    ManifestKey,
    PlanDocument,
    PlanManifest,
)
from basstler.plan.structure import Plan

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.fixture_plans import FixturePlanId, ForeignItemId
from basstler_testing.plan_dataset import InfoPlanItemId
from basstler_testing.scratch_repository import ScratchRepository

# %% the described plan

INFO_MANIFEST = PlanManifest.from_file(DatasetLocation.INFO_PLAN)
"""
The plan whose items are described.
"""


def info_of(item_identifier: InfoPlanItemId) -> ItemInfo:
    """
    :param item_identifier: An item of the described plan.
    :return: Its description, with the dataset's other plans beside the plan.
    """
    return ItemInfo.of_item(
        Plan.from_mapping(INFO_MANIFEST.content),
        item_identifier,
        PlanDirectory(DatasetLocation.PLANS),
    )


def recorded_problem(item_identifier: InfoPlanItemId) -> str:
    """
    :param item_identifier: An item of the described plan.
    :return: Its problem as the manifest holds it, one paragraph per line.
    """
    return INFO_MANIFEST.item_named(item_identifier).content[ManifestKey.PROBLEM.key]


# %% the problem


def test_the_summary_is_the_first_paragraph_of_the_problem():
    described = InfoPlanItemId.DESCRIBED
    assert info_of(described).summary == recorded_problem(described).splitlines()[0]


def test_the_details_hold_every_paragraph_of_the_problem():
    described = InfoPlanItemId.DESCRIBED
    assert (
        info_of(described).item.problem_paragraphs
        == recorded_problem(described).splitlines()
    )


def test_an_item_with_no_problem_says_so_in_place_of_a_summary():
    assert info_of(InfoPlanItemId.LAST).summary == MISSING_PROBLEM


# %% the item's place in the plan


def test_the_dependents_are_the_plans_own_then_other_plans():
    dependents = info_of(InfoPlanItemId.DESCRIBED).dependents
    assert [dependent.reference.text for dependent in dependents] == [
        InfoPlanItemId.WAITING,
        DependencyReference(ForeignItemId.DEPENDING_BACK, FixturePlanId.OTHER).text,
    ]


def test_the_dependencies_follow_the_items_depends_on():
    dependencies = info_of(InfoPlanItemId.DESCRIBED).dependencies
    assert [dependency.reference.text for dependency in dependencies] == (
        INFO_MANIFEST.item_named(InfoPlanItemId.DESCRIBED).dependencies
    )


# %% importance


def test_the_waiting_items_are_every_unfinished_item_waiting_on_the_item():
    assert info_of(InfoPlanItemId.DESCRIBED).waiting_identifiers == [
        InfoPlanItemId.WAITING,
        InfoPlanItemId.LAST,
    ]


def test_nothing_waits_on_a_finished_item():
    assert info_of(InfoPlanItemId.FINISHED).waiting_identifiers == []


@pytest.mark.parametrize(
    ("item_identifier", "is_on_longest_chain"),
    [(InfoPlanItemId.DESCRIBED, True), (InfoPlanItemId.LEAF, False)],
)
def test_an_item_on_the_longest_chain_of_work_is_told_apart(
    item_identifier: InfoPlanItemId, is_on_longest_chain: bool
):
    assert info_of(item_identifier).is_on_longest_chain is is_on_longest_chain


def test_the_other_unfinished_items_leave_the_item_itself_out():
    unfinished = [
        item for item in INFO_MANIFEST.items if item.status is not ItemStatus.DONE
    ]
    assert info_of(InfoPlanItemId.DESCRIBED).other_unfinished_count == (
        len(unfinished) - 1
    )


# %% rendering


def test_the_description_reads_summary_then_details():
    assert info_of(InfoPlanItemId.DESCRIBED).render() == (
        DatasetLocation.INFO_DESCRIBED_ITEM.read_text(encoding="utf-8").rstrip("\n")
    )


# %% the command


@pytest.fixture
def info_repository(
    scratch_repository: ScratchRepository, monkeypatch: pytest.MonkeyPatch
) -> ScratchRepository:
    """
    :return: A scratch repository, entered, whose notes branch carries the described
        plan and the other plan.
    """
    scratch_repository.install_hook_scripts(
        PluginLocation.PERSONAL_NOTES_CONFIGURATION_SCRIPT.name
    )
    scratch_repository.write("README.md", "scratch repo\n")
    scratch_repository.commit_everything("initial commit")
    other_manifest = DatasetLocation.PLANS / FixturePlanId.OTHER / PlanDocument.MANIFEST
    scratch_repository.publish_notes_branch(
        {
            PlanDocument.MANIFEST.path_within_notes_branch(
                INFO_MANIFEST.identifier
            ): DatasetLocation.INFO_PLAN.read_text(encoding="utf-8"),
            PlanDocument.ROADMAP.path_within_notes_branch(
                INFO_MANIFEST.identifier
            ): DatasetLocation.ROADMAP.read_text(encoding="utf-8"),
            PlanDocument.MANIFEST.path_within_notes_branch(
                FixturePlanId.OTHER
            ): other_manifest.read_text(encoding="utf-8"),
        }
    )
    scratch_repository.resolve_notes_remote_to()
    monkeypatch.chdir(scratch_repository.project_root)
    return scratch_repository


def test_the_command_prints_the_description_of_the_item_on_a_branch(
    info_repository: ScratchRepository, capsys: pytest.CaptureFixture[str]
):
    branch = INFO_MANIFEST.item_named(InfoPlanItemId.DESCRIBED).branch

    status = show_item_info(INFO_MANIFEST.identifier, branch=branch)

    assert (status, capsys.readouterr().out) == (
        ItemInfoExitCode.SUCCESS,
        DatasetLocation.INFO_DESCRIBED_ITEM.read_text(encoding="utf-8"),
    )


def test_the_command_refuses_an_item_the_plan_does_not_track(
    info_repository: ScratchRepository,
):
    with pytest.raises(ItemNotTrackedError):
        show_item_info(INFO_MANIFEST.identifier, ForeignItemId.ABSENT)
