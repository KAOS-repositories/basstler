"""
Tests for setup/feature_tips.py: the new features' hints as Claude Code spinner tips,
and whether the user's settings name the file holding them.
"""

from __future__ import annotations

import json
from pathlib import Path

import pydantic
import pytest
from annotated_types import MaxLen

from basstler.environment import UserDirectoryVariable
from basstler.github.release_version import ReleaseVersion
from basstler.locations import ClaudeCodeVariable, ProjectLocation
from basstler.package_map import Distribution
from basstler.playbook.feature_hint import FeatureHint
from basstler.playbook.personal_playbook import PersonalPlaybook
from basstler.playbook.playbook import PlaybookFile
from basstler.setup.feature_tips import (
    FeatureTips,
    FeatureTipsSetup,
    SpinnerTip,
    SpinnerTipsFile,
    SpinnerTipsSettings,
    TipsOverride,
    write_feature_tips,
)
from basstler.setup.locations import SetupUserDataLocation
from basstler.setup.report import CheckStatus
from basstler.text_file import TextFile

from basstler_testing.constants.paths import PlaybookSnippet
from basstler_testing.personal_playbook import PersonalPlaybookClone

ITEM_MODE_HINT = FeatureHint("item-mode", "Pin how kickoff runs with /plan-item-mode.")
"""
A hint a release declares.
"""

UPSTREAM_REVIEWS_HINT = FeatureHint("upstream-reviews", "Read upstream CI.")
"""
Another hint the same release declares.
"""


def write_settings(path: Path, settings: SpinnerTipsSettings) -> Path:
    """
    Write *settings* as a Claude Code settings file at *path*.

    :return: *path*.
    """
    TextFile(path).write(json.dumps(settings.to_json()))
    return path


# %% the tips


def test_each_hint_becomes_a_tip_keyed_by_its_feature():
    tips = FeatureTips((ITEM_MODE_HINT, UPSTREAM_REVIEWS_HINT), None).tips_file()
    assert [tip.identifier for tip in tips.tips] == [
        ITEM_MODE_HINT.feature,
        UPSTREAM_REVIEWS_HINT.feature,
    ]


@pytest.mark.parametrize(
    ("release", "expected"),
    [
        (
            ReleaseVersion(4, 13, 0),
            f"New in {Distribution.META_PACKAGE} 4.13.0: {UPSTREAM_REVIEWS_HINT.usage}",
        ),
        (None, f"New in {Distribution.META_PACKAGE}: {UPSTREAM_REVIEWS_HINT.usage}"),
    ],
)
def test_a_tip_names_the_release_when_there_is_one(release, expected):
    (tip,) = FeatureTips((UPSTREAM_REVIEWS_HINT,), release).tips_file().tips
    assert tip.text == expected


def test_a_release_without_hints_writes_no_tips():
    assert FeatureTips((), None).tips_file() == SpinnerTipsFile(())


def test_a_tip_identifier_longer_than_claude_code_accepts_is_refused():
    (longest,) = (
        constraint.max_length
        for constraint in SpinnerTip.__pydantic_fields__["identifier"].metadata
        if isinstance(constraint, MaxLen)
    )
    with pytest.raises(pydantic.ValidationError):
        SpinnerTip("x" * (longest + 1), "A tip.")


# %% the user's settings


def test_settings_naming_the_tips_file_show_the_tips(tmp_path):
    tips_file = tmp_path / "feature-tips.json"
    settings = write_settings(
        tmp_path / "settings.json",
        SpinnerTipsSettings(TipsOverride(str(tips_file))),
    )
    assert FeatureTipsSetup(settings, tips_file).status().status is CheckStatus.OK


def test_settings_naming_the_tips_file_under_the_home_directory_show_the_tips(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    tips_file = tmp_path / "feature-tips.json"
    settings = write_settings(
        tmp_path / "settings.json",
        SpinnerTipsSettings(TipsOverride("~/feature-tips.json")),
    )
    assert FeatureTipsSetup(settings, tips_file).status().status is CheckStatus.OK


def test_settings_without_a_tips_file_are_told_what_to_add(tmp_path):
    tips_file = tmp_path / "feature-tips.json"
    settings = write_settings(tmp_path / "settings.json", SpinnerTipsSettings())
    status = FeatureTipsSetup(settings, tips_file).status()
    wanted = SpinnerTipsSettings(TipsOverride(str(tips_file)))
    assert status.status is CheckStatus.INFORMATIONAL
    assert json.dumps(wanted.to_json()) in status.detail


def test_missing_settings_are_told_what_to_add(tmp_path):
    tips_file = tmp_path / "feature-tips.json"
    status = FeatureTipsSetup(tmp_path / "settings.json", tips_file).status()
    wanted = SpinnerTipsSettings(TipsOverride(str(tips_file)))
    assert status.status is CheckStatus.INFORMATIONAL
    assert json.dumps(wanted.to_json()) in status.detail


def test_settings_naming_another_tips_file_are_told_it_is_another(tmp_path):
    other_tips_file = tmp_path / "my-tips.json"
    settings = write_settings(
        tmp_path / "settings.json",
        SpinnerTipsSettings(TipsOverride(str(other_tips_file))),
    )
    status = FeatureTipsSetup(settings, tmp_path / "feature-tips.json").status()
    assert status.status is CheckStatus.INFORMATIONAL
    assert str(other_tips_file) in status.detail


def test_a_cloud_session_is_informed(tmp_path):
    status = FeatureTipsSetup(
        tmp_path / "settings.json", tmp_path / "feature-tips.json", True
    ).status()
    assert status.status is CheckStatus.INFORMATIONAL


# %% the command


def test_the_command_writes_the_playbooks_hints_as_tips(tmp_path, monkeypatch):
    project_root = tmp_path / "project"
    project_root.mkdir()
    TextFile(project_root / ProjectLocation.PLAYBOOK).write(
        TextFile(PlaybookSnippet.FEATURE_HINTS / ProjectLocation.PLAYBOOK).read()
    )
    monkeypatch.setenv(ClaudeCodeVariable.PROJECT_DIRECTORY, str(project_root))
    monkeypatch.setenv(UserDirectoryVariable.DATA_HOME.variable, str(tmp_path / "data"))

    write_feature_tips()

    written = TextFile(tmp_path / "data" / SetupUserDataLocation.FEATURE_TIPS).read()
    expected = FeatureTips(
        PlaybookFile(project_root).read().components_of(FeatureHint),
        ReleaseVersion.installed(Distribution.NOTES),
    ).tips_file()
    assert json.loads(written) == expected.to_json()


def test_the_command_writes_the_approved_personal_playbooks_hints_as_tips(
    tmp_path, monkeypatch
):
    clone = PersonalPlaybookClone.create(tmp_path / "project")
    clone.declare_project_playbook(PlaybookSnippet.EMPTY / ProjectLocation.PLAYBOOK)
    PersonalPlaybook(clone.root).approve(
        clone.publish(PlaybookSnippet.FEATURE_HINTS / ProjectLocation.PLAYBOOK)
    )
    monkeypatch.setenv(ClaudeCodeVariable.PROJECT_DIRECTORY, str(clone.root))
    monkeypatch.setenv(UserDirectoryVariable.DATA_HOME.variable, str(tmp_path / "data"))

    write_feature_tips()

    written = TextFile(tmp_path / "data" / SetupUserDataLocation.FEATURE_TIPS).read()
    expected = FeatureTips(
        PlaybookFile(PlaybookSnippet.FEATURE_HINTS).read().components_of(FeatureHint),
        ReleaseVersion.installed(Distribution.NOTES),
    ).tips_file()
    assert json.loads(written) == expected.to_json()
