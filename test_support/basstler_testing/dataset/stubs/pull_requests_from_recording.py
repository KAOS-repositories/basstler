"""
Stands in for :mod:`basstler.plan.merged_items.pull_requests`, reading pull requests
from the ``pr_data.json``-shaped file ``STUB_PULL_REQUESTS`` names instead of GitHub:

unset, no pull request exists; naming a missing file, every read gets no answer.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from basstler.github.client import HttpMethod
from basstler.github.exceptions import GitHubUnreachableError
from basstler.github.pull_request_source import PullRequestSource
from basstler.github.pull_request_state import PullRequestRecord
from basstler.github.repository import PullRequestReference, Repository

# %% recorded pull requests


@dataclass(frozen=True)
class RecordingPullRequestSource(PullRequestSource):
    """
    Pull requests answered from a recording file.
    """

    recording: Path | None
    """
    The recording, ``None`` when no pull request exists.
    """

    def pull_request(self, reference: PullRequestReference) -> PullRequestRecord | None:
        if self.recording is None:
            return None
        if not self.recording.is_file():
            raise GitHubUnreachableError(
                HttpMethod.GET, f"repos/{reference.repository}/pulls", "no recording"
            )
        recorded = PullRequestRecord.parse_by_repository(
            json.loads(self.recording.read_text())
        )
        return recorded.get(str(reference.repository), {}).get(str(reference.number))

    def issue_url(self, repository: Repository, number: int) -> str | None:
        return None


# %% the stand-in


def pull_request_source() -> PullRequestSource:
    """
    :return: The recording ``STUB_PULL_REQUESTS`` names.
    """
    recording = os.environ.get("STUB_PULL_REQUESTS")
    return RecordingPullRequestSource(recording and Path(recording))
