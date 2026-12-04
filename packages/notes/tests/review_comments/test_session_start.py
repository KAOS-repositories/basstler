"""
Tests that a session start collects the review comments.
"""

from __future__ import annotations

import basstler.review_comments
from basstler.personal_notes.contribution import NotesContribution
from basstler.playbook.plugin import PackageModuleCommand, SessionStartHook

# %% the hook


def test_a_session_start_collects_the_review_comments():
    """
    The notes contribute the collection as a session-start hook.
    """
    assert (
        SessionStartHook(PackageModuleCommand(basstler.review_comments))
        in NotesContribution.playbook_components
    )
