"""
Mirror a fork pull request's upstream review onto the fork pull request, as one comment
the fork's own Action keeps: a session asks for a refresh and reads the comment, and the
run the refresh starts reads the upstream and edits the comment.

Usage:
    # in a session: ask for a refresh, failing fast when no run starts
    "${BASSTLER_PYTHON}" -m basstler.upstream_reviews.mirror refresh --fork O/N \\
        --upstream O/N (--pull-request N | --branch B) [--remote R]
    # in a session: print the mirrored review
    "${BASSTLER_PYTHON}" -m basstler.upstream_reviews.mirror read --fork O/N \\
        (--pull-request N | --branch B)
    # on the runner: read the upstream and edit the comment
    python -m basstler.upstream_reviews.mirror publish --fork O/N --run <run id>
"""

from __future__ import annotations

import json
from pathlib import Path

from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.git.commands import GitCommandFailed, GitCommandRunner
from basstler.git.remote_branch import RemoteBranch
from basstler.github.client import GitHubRestClient
from basstler.github.remote import GitHubRemote
from basstler.github.repository import HasRepository, Repository
from basstler.github.sticky_comment import StickyComment
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile
from basstler.upstream_reviews.action.branch import ActionBranch, ActionFile
from basstler.upstream_reviews.clients import GitHubCommandLineClient
from basstler.upstream_reviews.environment import UpstreamReviewsVariable
from basstler.upstream_reviews.exceptions import (
    ActionUnavailable,
    MirrorNotInstalled,
)
from basstler.upstream_reviews.mirror.post import UpstreamReviewsPost
from basstler.upstream_reviews.mirror.publication import MirrorPublication
from basstler.upstream_reviews.mirror.refresh import (
    MirrorRefresh,
    MirrorRefreshes,
    MirrorRunStart,
)
from basstler.upstream_reviews.mirror.target import ForkPullRequestTarget

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""

# %% exit status


class MirrorExitCode(ExitCode):
    """
    What a mirror command's exit status tells the skill.
    """

    SUCCESS = 0
    """
    The command did what it was asked.
    """

    GIT_COMMAND_FAILED = 1
    """
    A git command failed, such as the fork refusing the refresh's push.
    """

    ACTION_UNAVAILABLE = 3
    """
    The fork's Action could not be asked: it is not installed, or no run started.
    """


# %% the commands

app = App(help=__doc__)
"""
The commands: asking for a refresh and reading the comment in a session, and
publishing it on the runner.
"""


@app.command
def refresh(
    *,
    fork: str,
    upstream: str,
    pull_request: int | None = None,
    branch: str | None = None,
    remote: str = "origin",
    project_root: Path | None = None,
) -> MirrorExitCode:
    """
    Ask the fork's mirror to read a fork pull request's upstream review again.

    :param fork: The fork, as ``owner/name``.
    :param upstream: The repository the fork's branches are contributed to.
    :param pull_request: The fork pull request's number.
    :param branch: The fork branch whose open pull request is meant, without a number.
    :param remote: The fork's remote in the clone.
    :param project_root: The clone, the working directory when not given.
    :return: :attr:`MirrorExitCode.SUCCESS` once a run has started.
    """
    fork_repository = Repository.parse(fork)
    github = GitHubRestClient()
    fork_pull_request = ForkPullRequestTarget.from_command_line(
        fork_repository, pull_request, branch
    ).find(github)
    refreshes = MirrorRefreshes(
        fork_repository,
        RemoteBranch(
            GitHubRemote(GitCommandRunner(project_root or Path.cwd()), remote),
            ActionBranch.NAME,
        ),
        Repository.parse(upstream),
    )
    installed = refreshes.installed_commit()
    if installed is None:
        raise MirrorNotInstalled(remote)
    commit = refreshes.commit_refresh(installed, fork_pull_request)
    refreshes.push_refresh(commit, fork_pull_request).raise_if_failed()
    run = MirrorRunStart(refreshes, fork_pull_request, github).started_run(commit)
    logger.info(
        f"Refreshing the upstream review of #{fork_pull_request.number} in "
        f"{run.web_url}; read it once that run ends."
    )
    return MirrorExitCode.SUCCESS


@app.command
def read(
    *, fork: str, pull_request: int | None = None, branch: str | None = None
) -> MirrorExitCode:
    """
    Print a fork pull request's mirrored upstream review.

    :param fork: The fork, as ``owner/name``.
    :param pull_request: The fork pull request's number.
    :param branch: The fork branch whose open pull request is meant, without a number.
    :return: :attr:`MirrorExitCode.SUCCESS`, also when nothing is mirrored yet: the
        line printed says so.
    """
    fork_repository = Repository.parse(fork)
    github = GitHubRestClient()
    fork_pull_request = ForkPullRequestTarget.from_command_line(
        fork_repository, pull_request, branch
    ).find(github)
    comment = StickyComment(fork_pull_request, UpstreamReviewsPost).find(github)
    if comment is None:
        logger.info(
            f"No upstream review is mirrored on #{fork_pull_request.number} yet: its branch was never "
            "contributed, or no refresh has run since."
        )
        return MirrorExitCode.SUCCESS
    post = UpstreamReviewsPost.from_markdown(comment.body)
    logger.info(
        f"Mirrored {comment.updated_at.isoformat()} {post.mirrored} "
        f"<{comment.web_url}>\n\n{post.report}"
    )
    return MirrorExitCode.SUCCESS


@app.command
def publish(
    *, fork: str, run: int, refresh_file: Path = Path(ActionFile.REFRESH)
) -> MirrorExitCode:
    """
    On the runner: read the upstream review the refresh names and edit its comment,
    reading failed jobs' logs with the fork's optional upstream-read token.

    :param fork: The repository the run runs in, as ``owner/name``.
    :param run: The Actions run's own number.
    :param refresh_file: The pushed refresh.
    :return: :attr:`MirrorExitCode.SUCCESS`.
    """
    fork_repository = Repository.parse(fork)
    publication = MirrorPublication(
        fork_repository,
        MirrorRefresh.from_json(
            json.loads(TextFile(refresh_file).read()), HasRepository(fork_repository)
        ),
        run,
        GitHubRestClient(),
        GitHubCommandLineClient(),
        GitHubCommandLineClient(
            token=UpstreamReviewsVariable.UPSTREAM_READ_TOKEN.read() or None
        ),
    )
    post = publication.publish()
    if post is None:
        logger.info(
            f"#{publication.refresh.fork_pull_request.number}'s branch has no pull request "
            f"on {publication.refresh.upstream}: nothing to mirror."
        )
        return MirrorExitCode.SUCCESS
    logger.info(post.report)
    return MirrorExitCode.SUCCESS


def main(arguments: list[str] | None = None) -> ExitCode:
    """
    Run the command, ending with :attr:`MirrorExitCode.ACTION_UNAVAILABLE` when the
    fork's Action could not be asked, and :attr:`MirrorExitCode.GIT_COMMAND_FAILED`
    when a git command failed.

    :param arguments: The command line, the process's own when not given.
    :return: The process exit code.
    """
    try:
        return app(arguments, result_action="return_value")
    except ActionUnavailable as failure:
        logger.error(f"{failure}")
        return MirrorExitCode.ACTION_UNAVAILABLE
    except GitCommandFailed as failure:
        logger.error(f"{failure}")
        return MirrorExitCode.GIT_COMMAND_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
