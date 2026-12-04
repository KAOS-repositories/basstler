"""
The files the review comments are kept in on the personal-notes branch.
"""

from __future__ import annotations

from basstler.locations import ProjectFile, ProjectLocation


class ReviewCommentLocation(ProjectFile):
    """
    Where the personal-notes branch keeps the review comments of its repository.
    """

    PULL_REQUESTS = ProjectLocation.PERSONAL_NOTES / "review-comments" / "pull-requests"
    """
    One record per pull request, named by its number.
    """

    COLLECTION = ProjectLocation.PERSONAL_NOTES / "review-comments" / "collection.json"
    """
    When a session start last collected the comments of updated pull requests.
    """
