"""
Tests for keeping a session's plan boards current: :mod:`basstler.plan_site.board_sync`
starting the update, and :class:`basstler.plan_site.plan_board.CheckoutBoards` running it.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import basstler.plan_site.plan_board
from basstler.git.commands import GitCommandRunner
from basstler.plan_site.board_sync import BoardSync, SessionHookInput
from basstler.playbook.plugin import HookEvent
from basstler.plan_site.plan_board import (
    BoardCommand,
    BoardOption,
    CheckoutBoards,
    RepositoryBoards,
)
from basstler.shell_configuration import PersonalNotesSetting
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.recorded_client import RecordedGitHubClient
from .test_plan_board import ISSUE_NUMBER, REPOSITORY, recorded_pull_requests

# %% a session's checkout

NOW = datetime(2026, 11, 30, 12, 0)
"""
The time the tests' hooks run at.
"""


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> GitCommandRunner:
    """
    :return: A clone whose ``origin`` is :data:`REPOSITORY` on GitHub, its notes at the
        default settings.
    """
    for setting in PersonalNotesSetting:
        monkeypatch.delenv(setting.environment_variable, raising=False)
    git = GitCommandRunner(tmp_path / "checkout")
    git.working_directory.mkdir()
    git.run("init", "--quiet")
    git.run("remote", "add", "origin", REPOSITORY.clone_url_under())
    return git


@pytest.fixture
def recorded_starts(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """
    :return: The command of every process the hooks start, none of them run.
    """
    starts: list[list[str]] = []
    start_process = subprocess.Popen

    def record(command: list[str], **options: object) -> object:
        """
        Record the sync command; start any other process, such as git, as it is.
        """
        if command[0] != sys.executable:
            return start_process(command, **options)
        starts.append(command)
        return command

    monkeypatch.setattr(subprocess, "Popen", record)
    return starts


# %% starting an update


def test_a_checkout_that_never_synced_is_due(checkout: GitCommandRunner):
    """
    Without a started update on record, the hooks start one.
    """
    assert BoardSync(checkout).is_due(NOW)


def test_the_hook_starts_the_sync_of_its_checkout(
    checkout: GitCommandRunner, recorded_starts: list[list[str]]
):
    """
    A due hook starts the sync command on the session's checkout.
    """
    BoardSync(checkout).start(NOW)

    assert recorded_starts == [
        [
            sys.executable,
            "-m",
            basstler.plan_site.plan_board.__spec__.name,
            BoardCommand.SYNC,
            BoardOption.PROJECT_ROOT,
            str(checkout.working_directory),
        ]
    ]


def test_a_sync_started_within_the_spacing_starts_no_other(
    checkout: GitCommandRunner, recorded_starts: list[list[str]]
):
    """
    A burst of turns starts one update.
    """
    sync = BoardSync(checkout)
    sync.start(datetime.now())

    assert sync.start(datetime.now()) is None


def test_a_sync_is_due_again_once_the_spacing_passed(
    checkout: GitCommandRunner, recorded_starts: list[list[str]]
):
    """
    Once :attr:`BoardSync.minimum_spacing` passed, the hooks start the next update.
    """
    sync = BoardSync(checkout)
    sync.start(datetime.now())

    assert sync.is_due(datetime.now() + sync.minimum_spacing + timedelta(seconds=1))


def test_a_session_s_end_syncs_however_recently_one_started(
    checkout: GitCommandRunner, recorded_starts: list[list[str]]
):
    """
    The session end's sync always starts, so the session's last plan state reaches the
    boards.
    """
    sync = BoardSync(checkout)
    sync.start(datetime.now())

    SessionHookInput.from_json({"hook_event_name": HookEvent.SESSION_END}).start(
        sync, datetime.now()
    )

    assert len(recorded_starts) == 2


def test_a_session_s_start_keeps_the_spacing(
    checkout: GitCommandRunner, recorded_starts: list[list[str]]
):
    """
    A session start soon after another sync starts none.
    """
    sync = BoardSync(checkout)
    sync.start(datetime.now())

    started = SessionHookInput.from_json(
        {"hook_event_name": HookEvent.SESSION_START}
    ).start(sync, datetime.now())

    assert started is None


# %% the update a session runs


def repository_answering(details: DatasetLocation) -> RecordedGitHubClient:
    """
    :param details: The repository resource GitHub answers with.
    :return: A client answering it for :data:`REPOSITORY`, with no comment on its
        tracking issue.
    """
    return RecordedGitHubClient(
        responses={REPOSITORY.api_path: json.loads(TextFile(details).read())},
        pages={REPOSITORY.issue_comments_path(ISSUE_NUMBER): [[]]},
    )


def test_a_public_repository_keeps_no_boards(checkout: GitCommandRunner):
    """
    The plan site shows a public repository's plans, so its boards are not written.
    """
    github = repository_answering(DatasetLocation.REPOSITORY_NOT_FORK)

    updated = CheckoutBoards(checkout, github).update(recorded_pull_requests())

    assert (updated, github.writes) == (True, [])


def test_a_repository_of_unknown_visibility_fails_the_update(
    checkout: GitCommandRunner,
):
    """
    The plan site leaves out a repository whose visibility GitHub would not say, so
    the update fails rather than reading it as shown there.
    """
    github = RecordedGitHubClient()

    updated = CheckoutBoards(checkout, github).update(recorded_pull_requests())

    assert (updated, github.writes) == (False, [])


def test_a_private_repository_s_boards_are_updated_from_its_notes_remote(
    checkout: GitCommandRunner, monkeypatch: pytest.MonkeyPatch
):
    """
    A private repository's notes are fetched from the checkout's notes remote, on its
    notes branch, and their boards updated.
    """
    fetched: list[tuple[object, ...]] = []

    def record(*arguments: object) -> bool:
        """
        Record the repository, clone URL and notes branch the update is given.
        """
        fetched.append(arguments[:3])
        return True

    monkeypatch.setattr(RepositoryBoards, "update_fetched", record)
    github = repository_answering(DatasetLocation.REPOSITORY_PRIVATE)

    updated = CheckoutBoards(checkout, github).update(recorded_pull_requests())

    assert (updated, fetched) == (
        True,
        [
            (
                REPOSITORY,
                REPOSITORY.clone_url_under(),
                PersonalNotesSetting.BRANCH.default,
            )
        ],
    )
