"""
The files and directories the recommender names.
"""

from __future__ import annotations

from basstler.locations import ProjectFile, ProjectLocation


class RecommenderProjectLocation(ProjectFile):
    """
    The recommender's files on the personal-notes branch.
    """

    PRIORITY_POLICY = ProjectLocation.PLANS / "_priorities.yaml"
    """
    The owner's priority policy, kept beside the hub file on the registry's notes.
    """
