"""
Keep the clone's review comments in its personal notes: by default collect those of the
pull requests updated since the last collection that no resolve read since, as a
session-start hook; or save and print one pull request's, for the session reading them.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.review_comments
    "${BASSTLER_PYTHON}" -m basstler.review_comments save --pull-request <number>
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from cyclopts import App

from basstler.exit_codes import CommandFailure, ExitCode, StackExitCode
from basstler.github.client import GitHubRestClient
from basstler.github.repository import PullRequestReference
from basstler.locations import ClaudeCodeVariable
from basstler.review_comments.collection import ReviewCommentCollection
from basstler.review_comments.notes import ReviewCommentNotes, ReviewCommentWrite
from basstler.review_comments.records import PullRequestReviewRecord
from basstler.standard_streams import StandardStreamHandler
from basstler.upstream_reviews.readers import ReadSource

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""

# %% the command line

app = App(help=__doc__)
"""
The commands: collecting by default, and saving one pull request's comments.
"""


def clone_notes(github: GitHubRestClient) -> ReviewCommentNotes:
    """
    :param github: Reads who can read the clone's repository and its notes repository.
    :return: The review comments of the clone the session works in.
    """
    project_root = Path(
        os.environ.get(ClaudeCodeVariable.PROJECT_DIRECTORY, Path.cwd())
    )
    return ReviewCommentNotes.of_clone(project_root, os.environ, github)


@app.default
def collect() -> StackExitCode:
    """
    Collect the review comments the clone's repository gained since the last collection.

    :return: :attr:`StackExitCode.SUCCESS`, also when nothing could be collected: the
        line printed says why.
    """
    github = GitHubRestClient()
    if github.found_credential is None:
        logger.info("Review comments were not collected: no GitHub token is available.")
        return StackExitCode.SUCCESS
    notes = clone_notes(github)
    collected = ReviewCommentCollection(
        notes,
        ReadSource.detect().reader(notes.repository, notes.repository.owner),
        github,
    ).collect(datetime.now(UTC))
    if collected is None:
        logger.info("Review comments were not collected: there are no personal notes.")
        return StackExitCode.SUCCESS
    if collected:
        numbers = ", ".join(f"#{pull_request.number}" for pull_request in collected)
        logger.info(
            f"Collected the review comments of {numbers} and pushed them to the "
            "personal-notes branch."
        )
    return StackExitCode.SUCCESS


@app.command
def save(*, pull_request: int) -> StackExitCode:
    """
    Save and print the review threads of one of the clone's own pull requests.

    :param pull_request: The pull request's number on the clone's repository.
    :return: :attr:`StackExitCode.SUCCESS`.
    """
    notes = clone_notes(GitHubRestClient())
    reader = ReadSource.detect().reader(notes.repository, notes.repository.owner)
    record = PullRequestReviewRecord.from_threads(
        PullRequestReference(notes.repository, pull_request),
        reader.read_review_threads(pull_request),
        datetime.now(UTC),
    )
    notes.save(ReviewCommentWrite(records=(record,)))
    logger.info(json.dumps(record.to_json(), indent=2))
    return StackExitCode.SUCCESS


def main() -> ExitCode:
    """
    Run the command, ending with the status a refusal carries.

    :return: The process exit code.
    """
    try:
        return app(result_action="return_value")
    except CommandFailure as failure:
        logger.error(f"{failure}")
        return failure.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
