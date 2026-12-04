"""
The paths a repository client reads a commit's checks from, for recording answers to
them.
"""

from __future__ import annotations

from basstler.github.repository_access import (
    CommitReport,
    GitHubRepository,
    GitHubRepositoryPath,
    ListingParameter,
)

# %% a commit's listings


def commit_report_path(
    repository: GitHubRepository, commit: str, report: CommitReport
) -> str:
    """
    :param repository: The repository client the listing is read through.
    :param commit: The commit the listing reports on.
    :param report: Which of its listings to read.
    :return: The path it is listed from.
    """
    return (
        f"/{repository.repository.api_path}{GitHubRepositoryPath.COMMITS}/{commit}/"
        f"{report}?{ListingParameter.PAGE_SIZE}={repository.page_size}"
    )
