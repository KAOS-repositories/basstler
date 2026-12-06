"""
Tests for plan/manifest_tools.py: reading a plan.yaml's id and items, validating it and
rendering the branch->plan-id reverse index.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

import basstler.plan.manifest_tools
from basstler.plan.dependencies import PlanDirectory
from basstler.plan.exceptions import PlanValidationError
from basstler.github.repository import Repository
from basstler.plan.manifest_tools import (
    BranchIndex,
    ManifestToolsCommand,
    ManifestToolsExitCode,
    ManifestToolsOption,
    PlanManifest,
    YamlBooleanCoercionError,
    main,
)
from basstler.plan.model import (
    ItemNotTrackedError,
    ItemStatus,
    ItemSummaryKey,
    ManifestKey,
    PlanDocument,
)

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.fixture_plans import (
    FixturePlanId,
    ForeignItemId,
    dataset_plan_repository,
    foreign_reference,
)
from basstler_testing.manifest_builders import manifest_item, minimal_plan
from basstler_testing.plan_dataset import LandedItemsPlan

SCRIPT_NAME = Path(basstler.plan.manifest_tools.__file__).name
"""
This script's own filename, read from the module rather than spelled again here.
"""


def write_manifest(
    directory: Path, plan_id: str, name: str = PlanDocument.MANIFEST
) -> Path:
    """
    Write a minimal plan.yaml with just an ``id`` field.

    :param directory: Where to write the manifest.
    :param plan_id: The manifest's ``id`` field, written verbatim (unquoted) - callers
        wanting a quoted value should write the file themselves instead.
    :param name: The manifest's filename.
    :return: The written file's path.
    """
    manifest_path = directory / name
    manifest_path.write_text(f"id: {plan_id}\n", encoding="utf-8")
    return manifest_path


# %% PlanManifest.identifier


def test_reads_the_id_field(tmp_path):
    manifest_path = write_manifest(tmp_path, "rdr-refactor")
    assert PlanManifest(manifest_path).identifier == "rdr-refactor"


def test_defaults_to_empty_string_when_id_is_missing(tmp_path):
    manifest_path = tmp_path / PlanDocument.MANIFEST
    manifest_path.write_text("title: No id here\n", encoding="utf-8")
    assert PlanManifest(manifest_path).identifier == ""


def test_raises_when_id_is_coerced_to_a_boolean(tmp_path):
    manifest_path = write_manifest(tmp_path, "no")
    with pytest.raises(YamlBooleanCoercionError, match="'id'"):
        PlanManifest(manifest_path).identifier


# %% BranchIndex.render


def _write_plan(plans_directory: Path, plan_id: str, items_yaml: str) -> None:
    plan_directory = plans_directory / plan_id
    plan_directory.mkdir(parents=True)
    (plan_directory / PlanDocument.MANIFEST).write_text(
        f"id: {plan_id}\nitems:\n{items_yaml}", encoding="utf-8"
    )


def test_indexes_every_item_branch(tmp_path):
    plans_directory = tmp_path / "plans"
    _write_plan(
        plans_directory,
        "plan-a",
        "  - branch: branch-1\n  - branch: branch-2\n",
    )
    content = BranchIndex(tmp_path, Path("plans"), PlanDocument.MANIFEST).render()
    assert content == "branch-1\tplan-a\nbranch-2\tplan-a\n"


def test_skips_items_with_no_branch(tmp_path):
    plans_directory = tmp_path / "plans"
    _write_plan(plans_directory, "plan-a", "  - title: no branch here\n")
    assert BranchIndex(tmp_path, Path("plans"), PlanDocument.MANIFEST).render() == ""


def test_empty_when_no_plans_exist(tmp_path):
    (tmp_path / "plans").mkdir()
    assert BranchIndex(tmp_path, Path("plans"), PlanDocument.MANIFEST).render() == ""


def test_first_plan_wins_on_a_duplicate_branch(tmp_path):
    plans_directory = tmp_path / "plans"
    _write_plan(plans_directory, "plan-a", "  - branch: shared\n")
    _write_plan(plans_directory, "plan-b", "  - branch: shared\n")
    content = BranchIndex(tmp_path, Path("plans"), PlanDocument.MANIFEST).render()
    # plans are scanned in sorted glob order, so plan-a wins over plan-b.
    assert content == "shared\tplan-a\n"


def test_warns_on_stderr_when_a_duplicate_branch_is_dropped(tmp_path, capsys):
    plans_directory = tmp_path / "plans"
    _write_plan(plans_directory, "plan-a", "  - branch: shared\n")
    _write_plan(plans_directory, "plan-b", "  - branch: shared\n")
    BranchIndex(tmp_path, Path("plans"), PlanDocument.MANIFEST).render()
    duplicate_manifest_path = plans_directory / "plan-b" / PlanDocument.MANIFEST
    assert capsys.readouterr().err == (
        f"plan/manifest_tools.py: duplicate branch 'shared' in "
        f"{duplicate_manifest_path} - keeping the first plan it was seen "
        "under, dropping this one.\n"
    )


def test_raises_when_plan_id_is_coerced_to_a_boolean(tmp_path):
    plans_directory = tmp_path / "plans"
    _write_plan(plans_directory, "no", "  - branch: branch-1\n")
    with pytest.raises(YamlBooleanCoercionError, match="'id'"):
        BranchIndex(tmp_path, Path("plans"), PlanDocument.MANIFEST).render()


def test_raises_when_a_branch_is_coerced_to_a_boolean(tmp_path):
    plans_directory = tmp_path / "plans"
    _write_plan(plans_directory, "plan-a", "  - branch: no\n")
    with pytest.raises(YamlBooleanCoercionError, match="'branch'"):
        BranchIndex(tmp_path, Path("plans"), PlanDocument.MANIFEST).render()


# %% main - subcommand dispatch


def test_main_dispatches_read_id(tmp_path, monkeypatch, capsys):
    manifest_path = write_manifest(tmp_path, "rdr-refactor")
    monkeypatch.setattr(
        sys,
        "argv",
        [SCRIPT_NAME, ManifestToolsCommand.READ_ID, str(manifest_path)],
    )
    exit_code = main()
    assert exit_code == ManifestToolsExitCode.SUCCESS
    assert capsys.readouterr().out.strip() == "rdr-refactor"


# %% PlanManifest.validate - checking a manifest before it is saved


def test_validation_accepts_a_manifest_the_plan_site_builds():
    """
    A manifest the plan site builds passes the save's validation.
    """
    PlanManifest(DatasetLocation.PLAN.value).validate()


def test_validation_refuses_a_manifest_the_plan_site_rejects():
    """
    A manifest saved past the plan site's own validation is one no plan page can be
    built from, so the save refuses it.
    """
    with pytest.raises(PlanValidationError):
        PlanManifest(DatasetLocation.PLAN_WITH_UNKNOWN_STATUS.value).validate()


# %% PlanManifest.validate - a manifest that names another plan


def validate_against_plans(tmp_path: Path, dependency_text: str) -> None:
    """
    Validate a one-item manifest depending on *dependency_text* against the fixture
    plans directory.

    :param tmp_path: Where the manifest is written.
    :param dependency_text: The one entry of that item's ``depends_on``.
    :raises PlanValidationError: If the reference does not resolve.
    """
    manifest_path = tmp_path / PlanDocument.MANIFEST
    manifest_path.write_text(
        yaml.safe_dump(
            minimal_plan(items=[manifest_item("a", depends_on=[dependency_text])])
        ),
        encoding="utf-8",
    )
    PlanManifest(manifest_path).validate(PlanDirectory(DatasetLocation.PLANS.value))


def test_validation_accepts_a_reference_the_plans_directory_resolves(tmp_path):
    """
    A reference into a plan the plans directory holds resolves.
    """
    validate_against_plans(tmp_path, foreign_reference(ForeignItemId.READY))


def test_validation_refuses_a_reference_to_a_plan_the_directory_lacks(tmp_path):
    """
    A reference into a plan the plans directory lacks is refused.
    """
    with pytest.raises(PlanValidationError):
        validate_against_plans(
            tmp_path, foreign_reference(ForeignItemId.READY, FixturePlanId.ABSENT)
        )


# %% PlanManifest.checkout_repository - the repository whose checkout saves a plan


def test_a_plan_for_another_repository_is_refused():
    """
    A plan for another repository than the saving checkout's is refused.
    """
    another_repository = Repository("another-owner", "another-repository")
    with pytest.raises(PlanValidationError):
        PlanManifest(DatasetLocation.PLAN.value).validate(
            checkout_repository=PlanManifest.checkout_repository(another_repository.url)
        )


def test_a_plan_saved_from_its_own_repository_is_accepted():
    """
    A clone URL names the same repository as the plan's ``owner/name``.
    """
    PlanManifest(DatasetLocation.PLAN.value).validate(
        checkout_repository=PlanManifest.checkout_repository(
            dataset_plan_repository().clone_url
        )
    )


def test_an_origin_naming_no_repository_is_refused(tmp_path):
    """
    An ``origin`` with no ``owner/name``, such as a local path, leaves nothing to
    compare the plan's repository against, so the plan is not saved.
    """
    with pytest.raises(PlanValidationError):
        PlanManifest.checkout_repository(str(tmp_path))


def test_no_origin_names_no_repository():
    """
    A manifest validated with no save in mind has no ``origin`` to compare against.
    """
    assert PlanManifest.checkout_repository(None) is None


# %% item - one item's slice of a plan


def test_item_summary_holds_the_one_item_and_the_plan_header():
    plan = LandedItemsPlan.read()
    item = plan.item_with_status(ItemStatus.IN_PROGRESS)
    summary = yaml.safe_load(plan.manifest.item_summary(item))
    assert summary == {
        ManifestKey.IDENTIFIER.key: plan.manifest.identifier,
        ManifestKey.TITLE.key: plan.manifest.content[ManifestKey.TITLE.key],
        ManifestKey.TRACKING_ISSUE.key: plan.manifest.content[
            ManifestKey.TRACKING_ISSUE.key
        ],
        ItemSummaryKey.ITEM.value: item.content,
    }


def test_an_item_the_plan_does_not_track_is_refused():
    with pytest.raises(ItemNotTrackedError):
        LandedItemsPlan.read().manifest.item_named("missing")


def test_a_branch_no_item_is_worked_on_is_refused():
    with pytest.raises(ItemNotTrackedError):
        LandedItemsPlan.read().manifest.item_on_branch("missing")


def test_main_dispatches_item_by_id(monkeypatch, capsys):
    plan = LandedItemsPlan.read()
    item = plan.item_with_status(ItemStatus.NOT_STARTED)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            SCRIPT_NAME,
            ManifestToolsCommand.ITEM,
            str(DatasetLocation.PLAN_WITH_LANDED_ITEMS),
            ManifestToolsOption.ITEM_IDENTIFIER,
            item.identifier,
        ],
    )
    assert main() == ManifestToolsExitCode.SUCCESS
    assert capsys.readouterr().out == plan.manifest.item_summary(item)


def test_main_dispatches_item_by_branch(monkeypatch, capsys):
    plan = LandedItemsPlan.read()
    item = plan.item_with_status(ItemStatus.IN_PROGRESS)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            SCRIPT_NAME,
            ManifestToolsCommand.ITEM,
            str(DatasetLocation.PLAN_WITH_LANDED_ITEMS),
            ManifestToolsOption.BRANCH,
            item.content[ManifestKey.BRANCH.key],
        ],
    )
    assert main() == ManifestToolsExitCode.SUCCESS
    assert capsys.readouterr().out == plan.manifest.item_summary(item)


# %% usage errors


def run_item(monkeypatch, selection: list[str]) -> None:
    """
    Run the item subcommand on the landed-items fixture plan.

    :param monkeypatch: pytest's monkeypatch fixture.
    :param selection: The options naming the item.
    """
    monkeypatch.setattr(
        sys,
        "argv",
        [
            SCRIPT_NAME,
            ManifestToolsCommand.ITEM,
            str(DatasetLocation.PLAN_WITH_LANDED_ITEMS),
            *selection,
        ],
    )
    main()


def test_item_with_no_selection_is_a_usage_error(monkeypatch):
    """
    An item named neither by id nor by branch cannot be looked up.
    """
    with pytest.raises(SystemExit) as exited:
        run_item(monkeypatch, [])
    assert exited.value.code == ManifestToolsExitCode.USAGE


def test_item_selected_both_by_id_and_by_branch_is_a_usage_error(monkeypatch):
    """
    An item named both ways could be named as two different items.
    """
    item = LandedItemsPlan.read().item_with_status(ItemStatus.IN_PROGRESS)
    with pytest.raises(SystemExit) as exited:
        run_item(
            monkeypatch,
            [
                ManifestToolsOption.ITEM_IDENTIFIER,
                item.identifier,
                ManifestToolsOption.BRANCH,
                item.content[ManifestKey.BRANCH.key],
            ],
        )
    assert exited.value.code == ManifestToolsExitCode.USAGE


def test_an_unknown_subcommand_is_a_usage_error(monkeypatch):
    """
    A subcommand the tool does not answer ends it as a usage error.
    """
    monkeypatch.setattr(sys, "argv", [SCRIPT_NAME, "no-such-subcommand"])
    with pytest.raises(SystemExit) as exited:
        main()
    assert exited.value.code == ManifestToolsExitCode.USAGE


# %% PlanManifest.saved_item_identifiers - a save requires a recommended model on a new item


def validate_as_save(manifest_path: Path, plans_directory: Path) -> None:
    """
    :param manifest_path: The manifest about to be saved.
    :param plans_directory: The plans, holding the manifest's saved copy if it has one.
    :raises PlanValidationError: If the save would add an item without a recommended
        model.
    """
    manifest = PlanManifest(manifest_path)
    manifest.validate(
        PlanDirectory(plans_directory),
        saved_item_identifiers=manifest.saved_item_identifiers(plans_directory),
    )


def write_plan(path: Path, item_identifiers: list[str]) -> Path:
    """
    :param path: The manifest to write.
    :param item_identifiers: The items it holds, none with a recommended model.
    :return: *path*.
    """
    items = [manifest_item(item, recommended_model=None) for item in item_identifiers]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(minimal_plan(items=items)), encoding="utf-8")
    return path


def test_a_save_refuses_a_new_item_without_a_recommended_model(tmp_path):
    """
    An item the saved copy lacks needs a recommended model to be saved.
    """
    plan_identifier = minimal_plan()[ManifestKey.IDENTIFIER.key]
    plans = tmp_path / "plans"
    write_plan(plans / plan_identifier / PlanDocument.MANIFEST, ["old"])
    saving = write_plan(tmp_path / PlanDocument.MANIFEST, ["old", "new"])

    with pytest.raises(PlanValidationError):
        validate_as_save(saving, plans)


def test_a_save_accepts_items_the_saved_plan_already_holds(tmp_path):
    """
    An item the saved copy already holds is saved without a recommended model.
    """
    plan_identifier = minimal_plan()[ManifestKey.IDENTIFIER.key]
    plans = tmp_path / "plans"
    write_plan(plans / plan_identifier / PlanDocument.MANIFEST, ["old"])
    saving = write_plan(tmp_path / PlanDocument.MANIFEST, ["old"])

    validate_as_save(saving, plans)


def test_a_save_of_a_new_plan_refuses_items_without_a_recommended_model(tmp_path):
    """
    Every item of a plan not saved before needs a recommended model.
    """
    saving = write_plan(tmp_path / PlanDocument.MANIFEST, ["new"])
    (tmp_path / "plans").mkdir()

    with pytest.raises(PlanValidationError):
        validate_as_save(saving, tmp_path / "plans")
