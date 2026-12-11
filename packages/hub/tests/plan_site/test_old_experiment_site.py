"""
Tests for building the plan site when one plan's item still writes the former
``experiment: true``: the build reports it, blocks that item on it, and builds every
plan.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

import pytest
import yaml
from markupsafe import escape

from basstler.plan.exceptions import MalformedExperiment
from basstler.plan.model import ManifestKey, PlanDocument
from basstler.plan_site.__main__ import RepositorySite, SiteFile
from basstler.plan_site.hub import NotesBranch, SiteAddress
from basstler.shell_configuration import PersonalNotesSetting
from basstler.text_file import TextFile
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.constants.site import SiteSampleText
from basstler_testing.plan_site.notes_remote import publish_notes
from basstler_testing.recorded_pull_requests import RecordedPullRequestSource

from .test_build_site import NOTES_REPOSITORY

# %% the dataset


class OldExperimentSitePlan(StrEnum):
    """
    The plan directories :attr:`DatasetLocation.SITE_PLANS_OLD_EXPERIMENT` holds.
    """

    DEPENDING = "depending-plan"
    """
    A valid plan whose item depends on :attr:`OLD_EXPERIMENT`'s item.
    """

    OLD_EXPERIMENT = "old-experiment"
    """
    A plan whose one item writes ``experiment: true``.
    """


def malformed_experiment() -> MalformedExperiment:
    """
    :return: What is wrong with the old experiment item's ``experiment``, as the
        dataset writes it.
    """
    manifest = yaml.safe_load(
        TextFile(
            DatasetLocation.SITE_PLANS_OLD_EXPERIMENT.value
            / OldExperimentSitePlan.OLD_EXPERIMENT
            / PlanDocument.MANIFEST
        ).read()
    )
    (item,) = manifest[ManifestKey.ITEMS.key]
    problem = MalformedExperiment.from_experiment(
        item[ManifestKey.EXPERIMENT.key], item[ManifestKey.IDENTIFIER.key]
    )
    assert problem is not None
    return problem


@pytest.fixture
def old_experiment_site(
    pull_request_source: RecordedPullRequestSource,
    tmp_path_factory: pytest.TempPathFactory,
) -> RepositorySite:
    """
    A site over the old-experiment dataset, published on a notes branch.
    """
    remotes = tmp_path_factory.mktemp("remotes")
    publish_notes(
        remotes,
        NOTES_REPOSITORY,
        {
            path.relative_to(DatasetLocation.SITE_PLANS_OLD_EXPERIMENT.value): TextFile(
                path
            ).read()
            for path in DatasetLocation.SITE_PLANS_OLD_EXPERIMENT.value.rglob("*")
            if path.is_file()
        },
    )
    notes = NotesBranch.fetch(
        NOTES_REPOSITORY,
        PersonalNotesSetting.BRANCH.default,
        str(remotes),
        tmp_path_factory.mktemp("scratch"),
    )
    return RepositorySite(
        address=SiteAddress(SiteSampleText.SITE_URL),
        pull_request_source=pull_request_source,
        notes=notes,
    )


# %% the build


def test_every_plan_is_built_beside_an_old_experiment(
    old_experiment_site: RepositorySite, tmp_path: Path
):
    """
    A plan depending on the old experiment's item, which reads that plan, is built too.
    """
    repository = old_experiment_site.build(tmp_path)

    assert sorted(summary.id for summary in repository.plans) == sorted(
        OldExperimentSitePlan
    )


def test_the_old_experiment_item_shows_the_problem_as_its_blocker(
    old_experiment_site: RepositorySite, tmp_path: Path
):
    old_experiment_site.build(tmp_path)

    page = TextFile(
        tmp_path
        / str(NOTES_REPOSITORY)
        / OldExperimentSitePlan.OLD_EXPERIMENT
        / SiteFile.PAGE
    ).read()

    assert escape(malformed_experiment().item_blocker) in page


def test_the_build_reports_the_old_experiment(
    old_experiment_site: RepositorySite,
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
):
    old_experiment_site.build(tmp_path)

    assert (
        f"{NOTES_REPOSITORY}/{OldExperimentSitePlan.OLD_EXPERIMENT}: "
        f"{malformed_experiment().item_blocker}"
    ) in capsys.readouterr().err
