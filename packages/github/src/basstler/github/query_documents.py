"""
The GraphQL documents the upstream reviews are read with, and their variables.
"""

from __future__ import annotations

from enum import StrEnum

from basstler.github.locations import GitHubPackageLocation
from basstler.text_file import TextFile

# %% the query documents


class QueryVariable(StrEnum):
    """
    The variables the query documents declare.
    """

    OWNER = "owner"
    NAME = "name"
    HEAD_REF_NAME = "headRefName"
    NUMBER = "number"
    THREAD_CURSOR = "threadCursor"
    REVIEW_CURSOR = "reviewCursor"
    PULL_REQUEST_CURSOR = "pullRequestCursor"


class GraphQLDocument(StrEnum):
    """
    The query documents, stored as ``.graphql`` files beside this script.
    """

    PULL_REQUEST_FOR_BRANCH = "pull_request_for_branch"
    REVIEW_THREADS_PAGE = "review_threads_page"
    OPEN_PULL_REQUEST_THREADS = "open_pull_request_threads"

    def read(self) -> str:
        """:return: The document's text."""
        return TextFile(GitHubPackageLocation.QUERIES / f"{self}.graphql").read()
