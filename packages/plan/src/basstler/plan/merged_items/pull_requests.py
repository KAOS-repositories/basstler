"""
Where recording merged items reads the plan's pull requests from.
"""

from __future__ import annotations

from basstler.github.pull_request_source import (
    GitHubPullRequestSource,
    PullRequestSource,
)

# %% the pull requests merged items are read from


def pull_request_source() -> PullRequestSource:
    """
    :return: GitHub, read with the session's credential and without the check states
        recording merged items never needs.
    """
    return GitHubPullRequestSource.from_environment(reads_check_states=False)
