"""
One read of an upstream pull request: which one, and how much of it.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

from basstler.github.repository import Repository
from basstler.upstream_reviews.clients import FailedJobReader
from basstler.upstream_reviews.failure_logs import FailureLogReader
from basstler.upstream_reviews.readers import PullRequestSource
from basstler.upstream_reviews.report import UpstreamPullRequestReport

# %% the request


@dataclass(frozen=True)
class UpstreamReadRequest:
    """
    One read of an upstream pull request: what to read, and how much of it.
    """

    upstream: Repository
    """
    The repository to read.
    """

    fork_owner: str
    """
    Whose branches to claim.
    """

    pull_request: int | None
    """
    The upstream pull request to read, when given by number.
    """

    branch: str | None
    """
    The fork branch whose upstream pull request to read, when given by branch.
    """

    failure_logs: bool
    """
    Whether to read the log behind each check that did not pass.
    """

    @classmethod
    def from_arguments(
        cls, arguments: argparse.Namespace, upstream: Repository
    ) -> UpstreamReadRequest:
        """
        :param arguments: A command line naming the pull request or branch, the fork
            owner and whether to read failure logs.
        :param upstream: The repository to read.
        :return: The request they describe.
        """
        return cls(
            upstream,
            arguments.fork_owner,
            arguments.pull_request,
            arguments.branch,
            arguments.failure_logs,
        )

    def report(
        self,
        reader: PullRequestSource,
        failed_jobs: FailedJobReader,
        include_resolved: bool,
    ) -> str:
        """
        Read the requested pull request and render its report.

        :param reader: What reads the pull request.
        :param failed_jobs: What reads the log behind a failed check.
        :param include_resolved: Whether to list resolved threads too.
        :return: The rendered markdown.
        :raises UpstreamPullRequestNotFound: If the branch has no upstream pull request.
        """
        number = self.pull_request or reader.resolve_pull_request_number(
            self.branch or ""
        )
        snapshot = reader.read_current_state(number)
        failure_logs = (
            FailureLogReader(failed_jobs, self.upstream).read(snapshot.checks)
            if self.failure_logs
            else []
        )
        return UpstreamPullRequestReport(
            snapshot, include_resolved=include_resolved, failure_logs=failure_logs
        ).render()
