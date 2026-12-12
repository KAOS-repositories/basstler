"""
Tests for :mod:`basstler.plan_site.merge_workflow_removal`: the command that proposes
removing the merge workflow an earlier release installed.
"""

from __future__ import annotations

import pytest

from basstler.exit_codes import StackExitCode
from basstler.locations import ClaudeCodeVariable
from basstler.plan_site.merge_workflow_removal import remove_merge_workflow

from basstler_testing.fork_checkout import ForkCheckout

# %% a repository no plan site lists


def test_a_repository_no_plan_site_lists_is_left_alone(
    fork_checkout: ForkCheckout,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """
    Without a recorded site no merge workflow was installed for it, and the repository's
    own workflows are none of the command's business.
    """
    monkeypatch.chdir(fork_checkout.project_root)
    monkeypatch.delenv(ClaudeCodeVariable.PROJECT_DIRECTORY, raising=False)

    exit_code = remove_merge_workflow()

    assert (exit_code, capsys.readouterr().out) == (StackExitCode.SUCCESS, "")
