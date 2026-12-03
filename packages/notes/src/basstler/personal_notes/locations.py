"""
The files and directories the personal notes name.
"""

from __future__ import annotations

from basstler.locations import ProjectFile, ProjectLocation


class PersonalNotesProjectLocation(ProjectFile):
    """
    The files the personal-notes branch keeps for its own tools.
    """

    CONTRIBUTOR_GIT_IDENTITIES = ProjectLocation.PERSONAL_NOTES / "git-identities"
    """
    The git identities of everyone else who shares the notes branch, one file per GitHub
    login.

    Mirrors ``CONTRIBUTOR_GIT_IDENTITIES_DIRECTORY`` in ``resolve-personal-notes-
    config.sh``.
    """

    SEEN_FEATURE_HINTS = ProjectLocation.PERSONAL_NOTES / "seen-feature-hints"
    """
    The features whose hint the user has been shown, one
    :attr:`basstler.playbook.feature_hint.FeatureHint.feature` per line.
    """
