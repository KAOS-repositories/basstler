"""
Tests for the ``basstler`` command, the entry point every v3 command is mounted on.
"""

from __future__ import annotations

import os
import subprocess
import sys
import sysconfig
from importlib.metadata import version
from pathlib import Path

import pytest

from basstler.__main__ import app, main
from basstler.locations import PackageLocation, ProjectLocation, WorkspaceLocation
from basstler.playbook.personal_playbook import PersonalPlaybook
from basstler.playbook.playbook import PlaybookFile

from basstler_testing.constants.environment import SearchPathVariable
from basstler_testing.constants.paths import PlaybookSnippet, RepositoryLocation
from basstler_testing.personal_command_group import GREETING, greeting_app
from basstler_testing.personal_playbook import PersonalPlaybookClone

INSTALLED_COMMAND = Path(sysconfig.get_path("scripts")) / PackageLocation.DIRECTORY.name
"""
The console script the package installs into the scripts directory of the interpreter
running the tests.
"""

# %% the version


@pytest.mark.parametrize(
    "invocation",
    [
        [str(INSTALLED_COMMAND)],
        [sys.executable, "-m", PackageLocation.DIRECTORY.name],
    ],
    ids=["console-script", "module-runner"],
)
def test_the_command_reports_the_installed_package_version(invocation):
    result = subprocess.run(
        [*invocation, "--version"], capture_output=True, encoding="utf-8", check=False
    )

    assert (result.returncode, result.stdout.strip()) == (
        0,
        version(PackageLocation.DIRECTORY.name),
    )


def refuse_to_read(playbook_file: PlaybookFile) -> None:
    """
    Stand in for :meth:`PlaybookFile.read`, failing the test that reads the playbook.

    :param playbook_file: The playbook file asked to be read.
    """
    pytest.fail(f"The playbook at {playbook_file} was read.")


def test_the_version_is_answered_without_reading_the_playbook(monkeypatch, capsys):
    """
    Reading the playbook imports every distribution, and the version needs none of them.
    """
    monkeypatch.setattr(PlaybookFile, "read", refuse_to_read)
    (version_flag,) = app.version_flags

    with pytest.raises(SystemExit) as finished:
        main([version_flag])

    assert (finished.value.code, capsys.readouterr().out.strip()) == (
        0,
        version(PackageLocation.DIRECTORY.name),
    )


# %% the personal playbook's commands


def test_an_approved_personal_playbook_adds_its_command_group(tmp_path):
    clone = PersonalPlaybookClone.create(tmp_path)
    PersonalPlaybook(clone.root).approve(
        clone.publish(PlaybookSnippet.PERSONAL_COMMAND_GROUP / ProjectLocation.PLAYBOOK)
    )

    result = subprocess.run(
        [sys.executable, "-m", PackageLocation.DIRECTORY.name, greeting_app.name[0]],
        cwd=clone.root,
        env={
            **os.environ,
            SearchPathVariable.IMPORT_PATH: str(
                RepositoryLocation.ROOT / WorkspaceLocation.TEST_SUPPORT
            ),
        },
        capture_output=True,
        encoding="utf-8",
        check=False,
    )

    assert (result.returncode, result.stdout.strip()) == (0, GREETING)
