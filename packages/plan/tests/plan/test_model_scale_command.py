"""
Tests for basstler.plan.model_scale_command: showing and picking the scale a person's plan
items are recommended on.
"""

from __future__ import annotations

from pathlib import PurePosixPath

import pytest

from basstler.locations import ProjectLocation
from basstler.plan.model_scale import ModelScale, ModelScaleSetting
from basstler.plan.model_scale_command import ModelScaleExitCode, set_scale, show_scale
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.scratch_repository import ScratchRepository

# %% the notes branch

SETTING_FILE = PurePosixPath(ProjectLocation.MODEL_SCALE)
"""
Where the scale setting sits on the notes branch.
"""

RULES_FILE = PurePosixPath(ProjectLocation.PLAN_RULES)
"""
A file the notes branch holds beside the scale setting.
"""


@pytest.fixture
def notes_repository(
    scratch_repository: ScratchRepository, monkeypatch: pytest.MonkeyPatch
) -> ScratchRepository:
    """
    :return: A scratch repository, entered, whose notes branch holds no scale setting.
    """
    scratch_repository.write("README.md", "scratch repo\n")
    scratch_repository.commit_everything("initial commit")
    scratch_repository.publish_notes_branch(
        {RULES_FILE: TextFile(DatasetLocation.REPOSITORY_RULES).read()}
    )
    scratch_repository.resolve_notes_remote_to()
    monkeypatch.chdir(scratch_repository.project_root)
    return scratch_repository


def published_setting(repository: ScratchRepository) -> ModelScaleSetting:
    """
    :return: The scale setting the notes remote carries now.
    """
    return ModelScaleSetting.from_yaml(repository.published_file(SETTING_FILE) or "")


# %% picking a scale


@pytest.mark.parametrize("scale", list(ModelScale))
def test_a_picked_scale_is_pushed(notes_repository: ScratchRepository, scale):
    """
    ``set`` writes the scale to the notes remote, whichever scale it is.
    """
    status = set_scale(scale)

    assert (status, published_setting(notes_repository)) == (
        ModelScaleExitCode.SUCCESS,
        ModelScaleSetting(scale),
    )


def test_picking_a_scale_leaves_the_other_notes_as_they_are(
    notes_repository: ScratchRepository,
):
    """
    The setting is one file of the notes branch; the others are untouched.
    """
    set_scale(ModelScale.MAX)

    assert (
        notes_repository.published_file(RULES_FILE)
        == TextFile(DatasetLocation.REPOSITORY_RULES).read()
    )


# %% showing the scale


def test_the_standard_scale_is_shown_until_one_is_picked(
    notes_repository: ScratchRepository, capsys: pytest.CaptureFixture[str]
):
    """
    ``show`` works on a notes branch that holds no setting file.
    """
    show_scale()

    assert capsys.readouterr().out.strip() == ModelScale.STANDARD.describe()


def test_the_picked_scale_is_shown_with_its_choice_for_each_difficulty(
    notes_repository: ScratchRepository, capsys: pytest.CaptureFixture[str]
):
    """
    ``show`` reads back what ``set`` pushed.
    """
    set_scale(ModelScale.MAX)
    capsys.readouterr()

    show_scale()

    assert capsys.readouterr().out.strip() == ModelScale.MAX.describe()
