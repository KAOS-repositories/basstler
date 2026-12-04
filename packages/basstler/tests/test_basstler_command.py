"""
Tests for the ``basstler`` command, the entry point every v3 command is mounted on.
"""

from __future__ import annotations

import subprocess
import sys
import sysconfig
from importlib.metadata import version
from pathlib import Path

import pytest

from basstler.__main__ import app, main
from basstler.locations import PackageLocation
from basstler.playbook.playbook import PlaybookFile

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
