"""
The files the review comments are kept in on the personal-notes branch.
"""

from __future__ import annotations

from pathlib import PurePosixPath

from basstler.locations import FileSuffix, ProjectFile, ProjectLocation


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

    @classmethod
    def pull_request_record(cls, number: int) -> PurePosixPath:
        """
        :param number: A pull request's number.
        :return: Where its record lives, from the notes branch's root.
        """
        return PurePosixPath(cls.PULL_REQUESTS.as_posix(), str(number)).with_suffix(
            FileSuffix.JSON
        )
