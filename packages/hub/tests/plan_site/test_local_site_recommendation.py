"""
Tests for recommending the local plan site to a user with private repositories.
"""

from __future__ import annotations

import pytest

from basstler.environment import EnvironmentFlag
from basstler.locations import ClaudeCodeVariable
from basstler.personal_notes.contribution import SetupPersonalNotesSkill
from basstler.plan_site.user_steps import LocalSiteRecommendation

# %% where the recommendation is made


def test_on_the_users_own_computer_the_install_command_is_recommended(
    monkeypatch: pytest.MonkeyPatch,
):
    """
    Outside a cloud session the recommendation gives the command that installs it here.
    """
    monkeypatch.delenv(ClaudeCodeVariable.REMOTE, raising=False)

    assert LocalSiteRecommendation.install_command in LocalSiteRecommendation.text


def test_in_a_cloud_session_setup_on_the_users_own_computer_is_recommended(
    monkeypatch: pytest.MonkeyPatch,
):
    """
    A cloud session's computer is not the user's, so the recommendation sends them to
    set it up from Claude Code on their own computer instead of naming a command here.
    """
    monkeypatch.setenv(ClaudeCodeVariable.REMOTE, EnvironmentFlag.TRUE)

    text = LocalSiteRecommendation.text

    assert (
        LocalSiteRecommendation.install_command in text,
        f"/{SetupPersonalNotesSkill.skill_name}" in text,
    ) == (False, True)
