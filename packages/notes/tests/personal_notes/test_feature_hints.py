"""
Tests for personal_notes/feature_hints.py: showing each feature hint once, and
remembering which were shown on the personal-notes branch.
"""

from __future__ import annotations

import json
from pathlib import PurePosixPath

import pytest

from basstler.git.commands import GitCommandRunner
from basstler.git.remote import Remote
from basstler.git.remote_branch import RemoteBranch
from basstler.github.release_version import ReleaseVersion
from basstler.locations import ClaudeCodeVariable, ProjectLocation
from basstler.package_map import Distribution
from basstler.personal_notes.feature_hints import (
    FeatureHintNotice,
    HookUserNotice,
    SeenFeatures,
    show_feature_hints,
)
from basstler.personal_notes.locations import PersonalNotesProjectLocation
from basstler.playbook.feature_hint import FeatureHint
from basstler.playbook.playbook import PlaybookFile
from basstler.text_file import TextFile

from basstler_testing.constants.notes import ScratchBranch
from basstler_testing.constants.paths import PlaybookSnippet
from basstler_testing.scratch_repository import ScratchRepository

ITEM_MODE_HINT = FeatureHint("item-mode", "Pin how kickoff runs with /plan-item-mode.")
"""
A hint the user has been shown in the tests that record one as seen.
"""

UPSTREAM_REVIEWS_HINT = FeatureHint("upstream-reviews", "Read upstream CI.")
"""
A hint a newer release adds.
"""

RECORD_PATH = PurePosixPath(PersonalNotesProjectLocation.SEEN_FEATURE_HINTS)
"""
Where the notes branch records the features shown.
"""


def notes_branch_with(
    repository: ScratchRepository, seen: SeenFeatures | None
) -> RemoteBranch[Remote]:
    """
    Publish a notes branch recording *seen*, or recording nothing when it is ``None``.

    :return: The notes branch as the hook reaches it.
    """
    repository.write("README.md", "scratch repo\n")
    repository.commit_everything("initial commit")
    files = {} if seen is None else {RECORD_PATH: seen.render() + "\n"}
    repository.publish_notes_branch(
        {ProjectLocation.PERSONAL_NOTES_DOCUMENT: "- a rule\n", **files}
    )
    repository.resolve_notes_remote_to()
    return RemoteBranch(
        Remote(
            GitCommandRunner(repository.project_root), str(repository.notes_remote_path)
        ),
        ScratchBranch.PERSONAL_NOTES,
    )


def recorded_features(repository: ScratchRepository) -> SeenFeatures:
    """
    :return: The features the notes remote's branch records as shown.
    """
    return SeenFeatures.from_text(repository.published_file(RECORD_PATH))


# %% the record


def test_a_record_reads_back_the_features_it_renders():
    seen = SeenFeatures(
        frozenset({ITEM_MODE_HINT.feature, UPSTREAM_REVIEWS_HINT.feature})
    )
    assert SeenFeatures.from_text(seen.render()) == seen


# %% which hints are shown


def test_a_first_record_shows_nothing_and_marks_every_hint_seen(scratch_repository):
    notice = FeatureHintNotice(
        (ITEM_MODE_HINT, UPSTREAM_REVIEWS_HINT),
        notes_branch_with(scratch_repository, None),
    )
    assert notice.take_unseen() == ()
    assert recorded_features(scratch_repository) == SeenFeatures(
        frozenset({ITEM_MODE_HINT.feature, UPSTREAM_REVIEWS_HINT.feature})
    )


def test_a_hint_new_since_the_record_is_shown(scratch_repository):
    notice = FeatureHintNotice(
        (ITEM_MODE_HINT, UPSTREAM_REVIEWS_HINT),
        notes_branch_with(
            scratch_repository, SeenFeatures(frozenset({ITEM_MODE_HINT.feature}))
        ),
    )
    assert notice.take_unseen() == (UPSTREAM_REVIEWS_HINT,)


def test_a_shown_hint_is_not_shown_again(scratch_repository):
    notice = FeatureHintNotice(
        (ITEM_MODE_HINT, UPSTREAM_REVIEWS_HINT),
        notes_branch_with(
            scratch_repository, SeenFeatures(frozenset({ITEM_MODE_HINT.feature}))
        ),
    )
    notice.take_unseen()
    assert notice.take_unseen() == ()


def test_recording_drops_features_no_longer_declared(scratch_repository):
    notice = FeatureHintNotice(
        (UPSTREAM_REVIEWS_HINT,),
        notes_branch_with(
            scratch_repository, SeenFeatures(frozenset({ITEM_MODE_HINT.feature}))
        ),
    )
    notice.take_unseen()
    assert recorded_features(scratch_repository) == SeenFeatures(
        frozenset({UPSTREAM_REVIEWS_HINT.feature})
    )


def test_without_a_notes_branch_nothing_is_shown(scratch_repository):
    scratch_repository.write("README.md", "scratch repo\n")
    scratch_repository.commit_everything("initial commit")
    scratch_repository.resolve_notes_remote_to()
    notes_branch = RemoteBranch(
        Remote(
            GitCommandRunner(scratch_repository.project_root),
            str(scratch_repository.notes_remote_path),
        ),
        ScratchBranch.PERSONAL_NOTES,
    )
    assert FeatureHintNotice((ITEM_MODE_HINT,), notes_branch).take_unseen() == ()


# %% the message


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
def test_the_message_names_the_release_when_there_is_one(release, expected):
    assert FeatureHintNotice.message((UPSTREAM_REVIEWS_HINT,), release) == expected


def test_the_message_gives_each_hint_a_line():
    message = FeatureHintNotice.message(
        (ITEM_MODE_HINT, UPSTREAM_REVIEWS_HINT), ReleaseVersion(4, 13, 0)
    )
    assert message.splitlines() == [
        FeatureHintNotice.message((ITEM_MODE_HINT,), ReleaseVersion(4, 13, 0)),
        FeatureHintNotice.message((UPSTREAM_REVIEWS_HINT,), ReleaseVersion(4, 13, 0)),
    ]


# %% the command


def test_the_command_prints_the_unseen_hints_as_a_notice_for_the_user(
    scratch_repository, monkeypatch, capsys
):
    project_root = scratch_repository.project_root
    TextFile(project_root / ProjectLocation.PLAYBOOK).write(
        TextFile(PlaybookSnippet.FEATURE_HINTS / ProjectLocation.PLAYBOOK).read()
    )
    first, second = PlaybookFile(project_root).read().components_of(FeatureHint)
    notes_branch_with(scratch_repository, SeenFeatures(frozenset({first.feature})))
    monkeypatch.setenv(ClaudeCodeVariable.PROJECT_DIRECTORY, str(project_root))

    show_feature_hints()

    notice = HookUserNotice(
        FeatureHintNotice.message(
            (second,), ReleaseVersion.installed(Distribution.NOTES)
        )
    )
    assert json.loads(capsys.readouterr().out) == notice.to_json()


def test_the_command_prints_nothing_once_every_hint_was_shown(
    scratch_repository, monkeypatch, capsys
):
    project_root = scratch_repository.project_root
    TextFile(project_root / ProjectLocation.PLAYBOOK).write(
        TextFile(PlaybookSnippet.FEATURE_HINTS / ProjectLocation.PLAYBOOK).read()
    )
    hints = PlaybookFile(project_root).read().components_of(FeatureHint)
    notes_branch_with(
        scratch_repository, SeenFeatures(frozenset(hint.feature for hint in hints))
    )
    monkeypatch.setenv(ClaudeCodeVariable.PROJECT_DIRECTORY, str(project_root))

    show_feature_hints()

    assert capsys.readouterr().out == ""
