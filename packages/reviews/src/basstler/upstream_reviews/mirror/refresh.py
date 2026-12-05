"""
Asking the fork's mirror to read fork pull requests' upstream reviews again: a push to
each pull request's own refresh branch, which starts its run.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Annotated

from basstler.git.commands import GitCommandResult, ProposedPush
from basstler.git.remote_branch import RemoteBranch
from basstler.github.client import GitHubReader
from basstler.github.remote import GitHubRemote
from basstler.github.repository import Repository
from basstler.github.run_listing import ListedRun, RunListing
from basstler.github.wire_form import RepositoryFullName
from basstler.json_model import ValidatedJSONModel
from basstler.upstream_reviews.action.branch import ActionBranch, ActionFile
from basstler.standard_streams import StandardStreamHandler
from basstler.upstream_reviews.exceptions import ActionRunNotStarted

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which warns of a refresh the fork refused.
"""

# %% what a refresh asks for


class MirrorRefresh(ValidatedJSONModel):
    """
    The fork pull request whose upstream review to mirror, and where to read it.
    """

    upstream: Annotated[Repository, RepositoryFullName()]
    """
    The repository the fork's branches are contributed to.
    """

    fork_pull_request: int
    """
    The fork pull request's number.
    """


# %% the session's side


@dataclass(frozen=True)
class MirrorRefreshes:
    """
    Refreshes of one fork's mirror, each pushed on its fork pull request's refresh
    branch, which starts that pull request's run.
    """

    fork: Repository
    """
    The fork whose mirror is asked.
    """

    action_branch: RemoteBranch[GitHubRemote]
    """
    The fork's Action branch, which every refresh branch starts from.
    """

    upstream: Repository
    """
    The repository the fork's branches are contributed to.
    """

    def installed_commit(self) -> str | None:
        """
        :return: The Action branch's commit, ``None`` when the fork has no Action branch,
            it cannot be fetched, or it carries no mirror workflow.
        """
        installed = self.action_branch.fetch_if_reachable()
        if installed is None:
            return None
        git = self.action_branch.repository.git
        if git.file_at(installed, ActionFile.MIRROR_WORKFLOW) is None:
            return None
        return installed

    def send(self, fork_pull_requests: Iterable[int]) -> dict[int, str]:
        """
        Push a refresh for each fork pull request, replacing any earlier one, without
        waiting for any run; a refresh the fork refuses is warned about and left out.

        :param fork_pull_requests: The fork pull requests whose upstream review to
            mirror.
        :return: Each pushed refresh commit by its fork pull request; none when the
            mirror is not installed.
        """
        numbers = list(dict.fromkeys(fork_pull_requests))
        if not numbers:
            return {}
        installed = self.installed_commit()
        if installed is None:
            return {}
        pushed: dict[int, str] = {}
        for number in numbers:
            commit = self.commit_refresh(installed, number)
            result = self.push_refresh(commit, number)
            if not result.succeeded:
                logger.warning(
                    f"the fork refused the refresh of #{number}: {result.error_output}"
                )
                continue
            pushed[number] = commit
        return pushed

    def refresh_branch(self, fork_pull_request: int) -> RemoteBranch[GitHubRemote]:
        """
        :param fork_pull_request: The fork pull request's number.
        :return: The branch whose push starts that pull request's run.
        """
        return RemoteBranch(
            self.action_branch.repository, ActionBranch.for_refresh(fork_pull_request)
        )

    def commit_refresh(self, installed: str, fork_pull_request: int) -> str:
        """
        :param installed: The Action branch's commit the refresh is committed on.
        :param fork_pull_request: The fork pull request whose upstream review to mirror.
        :return: The refresh commit, not yet pushed.
        """
        return self.refresh_branch(fork_pull_request).commit_on(
            installed,
            {ActionFile.REFRESH: MirrorRefresh(self.upstream, fork_pull_request)},
            f"Refresh the upstream review of #{fork_pull_request}",
        )

    def push_refresh(self, commit: str, fork_pull_request: int) -> GitCommandResult:
        """
        :param commit: The refresh commit.
        :param fork_pull_request: The fork pull request it refreshes.
        :return: The push replacing the pull request's refresh branch with it, which
            starts its run.
        """
        repository = self.action_branch.repository
        return repository.git.push(
            ProposedPush(
                repository.location,
                f"+{commit}:{self.refresh_branch(fork_pull_request).reference}",
            )
        )


@dataclass(frozen=True)
class MirrorRunStart:
    """
    The check that the run one pushed refresh asks for has started.
    """

    refreshes: MirrorRefreshes
    """
    The mirror the refresh was pushed to.
    """

    fork_pull_request: int
    """
    The fork pull request whose refresh was pushed.
    """

    runs: GitHubReader
    """
    What lists the fork's runs.
    """

    start_allowance: float = 20.0
    """
    How many seconds GitHub gets to start the run before the refresh fails.
    """

    poll_interval: float = 4.0
    """
    How many seconds pass between two looks for the run.
    """

    def started_run(self, commit: str) -> ListedRun:
        """
        :param commit: The pushed refresh.
        :return: The run GitHub started for it.
        :raises ActionRunNotStarted: If none started within :attr:`start_allowance`.
        """
        started = time.monotonic()
        while True:
            run = self.run_for(commit)
            if run is not None:
                return run
            elapsed = time.monotonic() - started
            if elapsed >= self.start_allowance:
                raise ActionRunNotStarted(self.refreshes.fork, int(elapsed))
            time.sleep(self.poll_interval)

    def run_for(self, commit: str) -> ListedRun | None:
        """
        :param commit: The pushed refresh.
        :return: The run started for it so far, ``None`` while there is none.
        """
        return RunListing.read(
            self.runs,
            self.refreshes.fork,
            self.refreshes.refresh_branch(self.fork_pull_request).name,
        ).run_for_commit(commit)
