"""
A recorded GitHub client that answers the opening of an issue as GitHub does.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from basstler.github.client import GitHubResponse, GitHubWrite
from basstler.github.issue import NewIssue

from basstler_testing.github.recorded_client import RecordedGitHubClient

# %% the client


@dataclass
class IssueOpeningClient(RecordedGitHubClient):
    """
    Records every write, and answers the opening of an issue with :attr:`opened_issue`.
    """

    opened_issue: Any = field(kw_only=True)
    """
    The issue GitHub answers an opening with, as its API returns it.
    """

    def attempt_send(self, write: GitHubWrite) -> GitHubResponse:
        """
        Like :meth:`RecordedGitHubClient.attempt_send`, but an opened issue is answered
        with :attr:`opened_issue`.
        """
        super().attempt_send(write)
        if isinstance(write, NewIssue):
            return GitHubResponse(self.opened_issue)
        return GitHubResponse(write.to_json())
