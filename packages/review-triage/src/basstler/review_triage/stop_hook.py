"""
The turn-end step marking the mechanical files of the pull request the session works on
viewed, once for each head commit, after every step that changes the pull request.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubReader, GitHubRestClient
from basstler.github.repository import HasRepository, Repository
from basstler.github.rest_models import PullRequestAtHead, RestPullRequestSummary
from basstler.playbook.turn_end import (
    ContinuedTurn,
    EndingTurn,
    LaterStepsHeld,
    TurnEndPhase,
    TurnEndStep,
)
from basstler.review_triage.locations import ReviewTriageStateLocation
from basstler.review_triage.command_line import mark_viewed

# %% the pull request of the session


@dataclass(frozen=True)
class SessionPullRequest(HasRepository):
    """
    The open pull request of the branch a session has checked out in its repository, and
    whether the files of its current head are marked viewed.
    """

    git: GitCommandRunner
    """
    The checkout the session works in.
    """

    client: GitHubReader
    """
    Reads the repository's pull requests.
    """

    @property
    def stamp(self) -> Path:
        """
        The file recording the head the files were last marked viewed at.
        """
        return self.git.repository_state_path(
            ReviewTriageStateLocation.VIEWED_MARKING_STAMP
        )

    def unmarked(self) -> RestPullRequestSummary | None:
        """
        :return: The pull request of the checked-out branch when the files of its
            current head are not marked viewed yet, ``None`` when there is none or they
            are.
        """
        branch = self.git.checked_out_branch()
        if not branch:
            return None
        pages = self.client.get_pages(
            self.repository.open_pull_requests_from_branch_path(branch)
        )
        listed = [
            RestPullRequestSummary.from_json(entry) for page in pages for entry in page
        ]
        if not listed:
            return None
        pull_request = listed[0]
        marked = self.marked_head()
        if marked is not None and marked.is_at(pull_request):
            return None
        return pull_request

    def marked_head(self) -> PullRequestAtHead | None:
        """
        :return: The head the files were last marked viewed at, ``None`` when they never
            were.
        """
        if not self.stamp.exists():
            return None
        return PullRequestAtHead.from_json(
            json.loads(self.stamp.read_text(encoding="utf-8"))
        )

    def record_marked(self, pull_request: RestPullRequestSummary) -> None:
        """
        :param pull_request: The pull request whose files were just marked viewed, at
            the head it has now.
        """
        self.stamp.parent.mkdir(parents=True, exist_ok=True)
        self.stamp.write_text(
            json.dumps(PullRequestAtHead.from_json(pull_request.to_json()).to_json()),
            encoding="utf-8",
        )


# %% the turn's end


@dataclass(frozen=True)
class MarkViewedStep(TurnEndStep):
    """
    Marks the checked-out branch's pull request viewed, unless it already is at its
    current head or the branch has none open; a failure to mark raises.
    """

    @classproperty
    def phase(cls) -> TurnEndPhase:
        return TurnEndPhase.ACT_ON_PUSHED_WORK

    def run(
        self, project_root: Path, turn: EndingTurn
    ) -> ContinuedTurn | LaterStepsHeld | None:
        git = GitCommandRunner(project_root)
        session = SessionPullRequest(
            Repository.from_name_or_remote(None, git), git, GitHubRestClient()
        )
        pull_request = session.unmarked()
        if pull_request is not None:
            mark_viewed(pull_request.number)
            session.record_marked(pull_request)
        return None
