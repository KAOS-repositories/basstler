"""
The mirror's run: a fork pull request's upstream review, read with the runner's
credential and published as the pull request's one :class:`UpstreamReviewsPost`.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.github.client import GitHubClient
from basstler.github.repository import Repository
from basstler.github.rest_models import RestPullRequestSummary
from basstler.github.sticky_comment import StickyComment
from basstler.upstream_reviews.clients import GraphQLClient, JobOutputReader
from basstler.upstream_reviews.mirror.post import UpstreamReviewsPost
from basstler.upstream_reviews.mirror.refresh import MirrorRefresh
from basstler.upstream_reviews.readers import UpstreamPullRequestReader
from basstler.upstream_reviews.request import UpstreamReadRequest

# %% the run


@dataclass(frozen=True)
class MirrorPublication:
    """
    One run of the mirror over the fork pull request a refresh names.
    """

    fork: Repository
    """
    The repository the run runs in, whose pull request it comments on.
    """

    refresh: MirrorRefresh
    """
    What to mirror.
    """

    run: int
    """
    The Actions run's own number, linked from the comment.
    """

    github: GitHubClient
    """
    What reads the fork pull request and writes its comment.
    """

    graphql: GraphQLClient
    """
    What reads the upstream pull request.
    """

    failed_jobs: JobOutputReader
    """
    What reads the log behind each upstream check that failed.
    """

    @property
    def sticky_comment(self) -> StickyComment[UpstreamReviewsPost]:
        """:return: The fork pull request's comment the review is mirrored in."""
        return StickyComment(self.refresh.fork_pull_request, UpstreamReviewsPost)

    def publish(self) -> UpstreamReviewsPost | None:
        """
        Read the fork pull request's upstream review and edit its comment to hold it.

        :return: The published post, ``None`` when the branch was never contributed
            upstream and so has nothing to mirror.
        :raises GitHubRequestFailed: If the fork refuses a read or the comment.
        :raises UpstreamReadError: If reading the upstream fails.
        """
        fork_pull_request = RestPullRequestSummary.from_json(
            self.github.get(
                self.fork.pull_request_path(self.refresh.fork_pull_request.number)
            )
        )
        head = fork_pull_request.head
        reader = UpstreamPullRequestReader(
            self.graphql, self.refresh.upstream, self.fork.owner
        )
        number = reader.find_pull_request_number(head.name)
        if number is None:
            return None
        read = UpstreamReadRequest(
            self.refresh.upstream, self.fork.owner, number, None, failure_logs=True
        )
        post = UpstreamReviewsPost(
            mirrored=(
                f"By [run {self.run}]({self.fork.workflow_run_url(self.run)}), "
                f"at `{head.commit}` of `{head.name}`."
            ),
            report=read.report(reader, self.failed_jobs, include_resolved=False),
        )
        self.sticky_comment.publish(self.github, post)
        return post
