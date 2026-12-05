"""
Tests for recording an item in its plan.
"""

from __future__ import annotations

import pytest

from basstler.plan.difficulty import ItemDifficulty
from basstler.plan.item_bootstrap.exceptions import (
    IncompleteNewItemError,
    PlanSaveRefusedError,
    UnknownPlanError,
)
from basstler.plan.item_bootstrap.vocabulary import PlanItemBootstrapExitCode
from basstler.plan.model import (
    ItemStatus,
    ManifestKey,
    PlanDocument,
    PlanItem,
)
from basstler.plan.work_classification import ItemKind
from basstler.plan.size_limits import (
    Roadmap,
)

from basstler_testing.manifest_builders import ITEM_SOURCE
from basstler_testing.scratch_repository import ScratchRepository
from .bootstrap_scenario import (
    EXISTING_ITEM,
    NEW_ITEM,
    PLAN_MANIFEST,
    PLAN_ROADMAP,
    an_entry_over_the_length_limit,
    manifest_line,
    published_items,
    published_plan,
    record_request,
    the_length_violation_of,
)

# %% recording an item


def test_recording_an_existing_item_sets_its_status(
    bootstrap_repository: ScratchRepository,
):
    result = record_request(bootstrap_repository).record(
        project_root=bootstrap_repository.project_root
    )

    assert result.exit_code is PlanItemBootstrapExitCode.SUCCESS
    published = published_plan(bootstrap_repository)
    assert (
        manifest_line(ManifestKey.STATUS, ItemStatus.IN_PROGRESS.value)
        in published[PlanDocument.MANIFEST]
    )


def test_recording_leaves_every_other_manifest_line_byte_identical(
    bootstrap_repository: ScratchRepository,
):
    record_request(bootstrap_repository).record(
        project_root=bootstrap_repository.project_root
    )

    expected = PLAN_MANIFEST.replace(
        manifest_line(ManifestKey.STATUS, ItemStatus.NOT_STARTED.value),
        manifest_line(ManifestKey.STATUS, ItemStatus.IN_PROGRESS.value),
        1,
    )
    assert published_plan(bootstrap_repository)[PlanDocument.MANIFEST] == expected


def test_recording_appends_the_roadmap_entry_without_rewriting_the_roadmap(
    bootstrap_repository: ScratchRepository,
):
    entry = "A rule the item settled,\nwritten over two lines."
    record_request(bootstrap_repository, roadmap_entry=entry).record(
        project_root=bootstrap_repository.project_root
    )

    roadmap = published_plan(bootstrap_repository)[PlanDocument.ROADMAP]
    assert roadmap == record_request(
        bootstrap_repository, roadmap_entry=entry
    ).roadmap_after(PLAN_ROADMAP)
    assert Roadmap.from_text(roadmap).entries[-1] == " ".join(entry.split())


def test_recording_without_a_roadmap_entry_leaves_the_roadmap_untouched(
    bootstrap_repository: ScratchRepository,
):
    record_request(bootstrap_repository).record(
        project_root=bootstrap_repository.project_root
    )

    assert published_plan(bootstrap_repository)[PlanDocument.ROADMAP] == PLAN_ROADMAP


def test_a_refused_save_carries_the_reason_the_plan_save_gave(
    bootstrap_repository: ScratchRepository,
):
    entry = an_entry_over_the_length_limit()

    with pytest.raises(PlanSaveRefusedError) as refusal:
        record_request(bootstrap_repository, roadmap_entry=entry).record(
            project_root=bootstrap_repository.project_root
        )

    assert str(the_length_violation_of(entry)) in refusal.value.detail


def test_a_refused_save_leaves_the_published_plan_untouched(
    bootstrap_repository: ScratchRepository,
):
    request = record_request(
        bootstrap_repository, roadmap_entry=an_entry_over_the_length_limit()
    )

    with pytest.raises(PlanSaveRefusedError):
        request.record(project_root=bootstrap_repository.project_root)

    assert published_plan(bootstrap_repository) == {
        PlanDocument.MANIFEST: PLAN_MANIFEST,
        PlanDocument.ROADMAP: PLAN_ROADMAP,
    }


def test_recording_a_new_item_appends_it_to_the_manifest(
    bootstrap_repository: ScratchRepository,
):
    """
    A new item's block is added after the last item, in the schema's field order.
    """
    record_request(
        bootstrap_repository,
        item_identifier=NEW_ITEM,
        title="A brand new item",
        track="a-track",
        status=ItemStatus.NOT_STARTED,
        kind=ItemKind.FEATURE,
        difficulty=ItemDifficulty.ROUTINE,
    ).record(project_root=bootstrap_repository.project_root)

    manifest = published_plan(bootstrap_repository)[PlanDocument.MANIFEST]
    assert manifest.startswith(PLAN_MANIFEST)
    assert manifest.endswith(
        ManifestKey.IDENTIFIER.render(NEW_ITEM, opening_the_item=True)
        + manifest_line(ManifestKey.TITLE, "A brand new item")
        + manifest_line(ManifestKey.BRANCH, None)
        + manifest_line(ManifestKey.TRACK, "a-track")
        + manifest_line(ManifestKey.DEPENDS_ON, ())
        + manifest_line(ManifestKey.STATUS, ItemStatus.NOT_STARTED.value)
        + manifest_line(ManifestKey.DIFFICULTY, ItemDifficulty.ROUTINE.value)
        + manifest_line(ManifestKey.KIND, ItemKind.FEATURE.value)
    )


def test_recording_a_new_item_writes_its_difficulty(
    bootstrap_repository: ScratchRepository,
):
    """
    The difficulty a new item is recorded with is the one its entry holds.
    """
    record_request(
        bootstrap_repository,
        item_identifier=NEW_ITEM,
        title="A brand new item",
        track="a-track",
        status=ItemStatus.NOT_STARTED,
        kind=ItemKind.FEATURE,
        difficulty=ItemDifficulty.DESIGN,
    ).record(project_root=bootstrap_repository.project_root)

    manifest = published_plan(bootstrap_repository)[PlanDocument.MANIFEST]
    assert manifest.endswith(
        manifest_line(ManifestKey.STATUS, ItemStatus.NOT_STARTED.value)
        + manifest_line(ManifestKey.DIFFICULTY, ItemDifficulty.DESIGN.value)
        + manifest_line(ManifestKey.KIND, ItemKind.FEATURE.value)
    )


def test_recording_an_existing_item_sets_its_difficulty(
    bootstrap_repository: ScratchRepository,
):
    """
    Recording an item the plan holds replaces the difficulty it had.
    """
    record_request(bootstrap_repository, difficulty=ItemDifficulty.MECHANICAL).record(
        project_root=bootstrap_repository.project_root
    )

    assert (
        manifest_line(ManifestKey.DIFFICULTY, ItemDifficulty.MECHANICAL.value)
        in published_plan(bootstrap_repository)[PlanDocument.MANIFEST]
    )


def test_recording_a_new_item_writes_its_sources(
    bootstrap_repository: ScratchRepository,
):
    record_request(
        bootstrap_repository,
        item_identifier=NEW_ITEM,
        title="A brand new item",
        track="a-track",
        status=ItemStatus.NOT_STARTED,
        kind=ItemKind.FEATURE,
        sources_to_add=[ITEM_SOURCE],
    ).record(project_root=bootstrap_repository.project_root)

    item = PlanItem(published_items(bootstrap_repository)[NEW_ITEM])
    assert item.sources == [ITEM_SOURCE]


def test_recording_an_existing_item_sets_its_sources(
    bootstrap_repository: ScratchRepository,
):
    record_request(bootstrap_repository, sources_to_add=[ITEM_SOURCE]).record(
        project_root=bootstrap_repository.project_root
    )

    item = PlanItem(published_items(bootstrap_repository)[EXISTING_ITEM])
    assert item.sources == [ITEM_SOURCE]


def test_recording_without_sources_leaves_the_items_sources(
    bootstrap_repository: ScratchRepository,
):
    record_request(bootstrap_repository, sources_to_add=[ITEM_SOURCE]).record(
        project_root=bootstrap_repository.project_root
    )

    record_request(bootstrap_repository).record(
        project_root=bootstrap_repository.project_root
    )

    item = PlanItem(published_items(bootstrap_repository)[EXISTING_ITEM])
    assert item.sources == [ITEM_SOURCE]


def test_recording_a_new_item_without_a_difficulty_names_the_key_it_needs(
    bootstrap_repository: ScratchRepository,
):
    """
    A new item cannot be recorded before its difficulty is judged.
    """
    with pytest.raises(IncompleteNewItemError) as refusal:
        record_request(
            bootstrap_repository,
            item_identifier=NEW_ITEM,
            title="A brand new item",
            track="a-track",
            status=ItemStatus.NOT_STARTED,
            difficulty=None,
        ).record(project_root=bootstrap_repository.project_root)

    assert refusal.value.missing_keys == (ManifestKey.DIFFICULTY,)


def test_recording_a_new_item_without_a_title_names_the_key_it_needs(
    bootstrap_repository: ScratchRepository,
):
    """
    A new item cannot be recorded without a title.
    """
    with pytest.raises(IncompleteNewItemError) as refusal:
        record_request(
            bootstrap_repository,
            item_identifier=NEW_ITEM,
            track="a-track",
            status=ItemStatus.NOT_STARTED,
            difficulty=ItemDifficulty.ROUTINE,
        ).record(project_root=bootstrap_repository.project_root)

    assert refusal.value.missing_keys == (ManifestKey.TITLE,)


def test_recording_against_an_unknown_plan_is_refused(
    bootstrap_repository: ScratchRepository,
):
    with pytest.raises(UnknownPlanError) as refusal:
        record_request(bootstrap_repository, plan_identifier="no-such-plan").record(
            project_root=bootstrap_repository.project_root
        )

    assert refusal.value.plan_identifier == "no-such-plan"
