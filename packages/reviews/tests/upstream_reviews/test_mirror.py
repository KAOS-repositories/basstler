"""
Tests for the fork's mirror of upstream reviews: the comment it keeps, the run that
publishes it, and the refreshes a session pushes to start that run.

The refreshes run against a real git remote - a bare repository standing in for the
fork - so pushing a refresh is exercised as git commands.
"""

from __future__ import annotations

import json

import pytest

import basstler.upstream_reviews.mirror.refresh
from basstler.git.branch import Branch
from basstler.git.environment import GitVariable
from basstler.github.issue import IssueComment, IssueCommentEdit
from basstler.github.repository import HasRepository, PullRequestReference
from basstler.upstream_reviews.action.branch import (
    ActionBranch,
    ActionFile,
    ActionInstallation,
)
from basstler.upstream_reviews.exceptions import (
    ActionRunNotStarted,
    ForkPullRequestNotFound,
)
from basstler.upstream_reviews.mirror.__main__ import MirrorExitCode, main
from basstler.upstream_reviews.mirror.post import UpstreamReviewsPost
from basstler.upstream_reviews.mirror.publication import MirrorPublication
from basstler.upstream_reviews.mirror.refresh import (
    MirrorRefresh,
    MirrorRefreshes,
    MirrorRunStart,
)
from basstler.upstream_reviews.mirror.target import (
    ForkPullRequestTarget,
    NumberedForkPullRequest,
    OpenPullRequestOfBranch,
)
from basstler.upstream_reviews.readers import UpstreamPullRequestReader
from basstler.upstream_reviews.request import UpstreamReadRequest

from basstler_testing.github.recorded_client import RecordedGitHubClient
from basstler_testing.upstream_reviews.replay import (
    RecordedJobLog,
    RecordedResponse,
    RecordedRestResponse,
    ReplayingClient,
    ReplayingJobOutputReader,
)
from .test_action import (
    BRANCH_OR_TAG,
    FORK,
    Fork,
    ListedRuns,
    SteppedClock,
    git,
    run,
)
from .test_command_line import (
    RECORDED_PULL_REQUEST_NUMBER,
    UPSTREAM,
    Example,
    failing_job_identifier,
)

FORK_PULL_REQUEST = PullRequestReference(FORK, 42)
"""
The fork pull request whose upstream review is mirrored.
"""

OTHER_FORK_PULL_REQUEST = PullRequestReference(FORK, 43)
"""
A second fork pull request, refreshed at the same time.
"""

RUN = 7
"""
The mirror run that publishes.
"""

REFRESH = MirrorRefresh(UPSTREAM, FORK_PULL_REQUEST)
"""
What every refresh here asks for.
"""

# %% the comment


def test_the_comment_reads_back_as_the_post_it_was_written_from():
    post = UpstreamReviewsPost(mirrored="By run 7.", report="## Checks\n\nAll passed.")

    assert UpstreamReviewsPost.from_markdown(post.markdown) == post


# %% the fork pull request a command is pointed at


def test_a_number_given_is_the_pull_request():
    target = ForkPullRequestTarget.from_command_line(
        FORK, FORK_PULL_REQUEST.number, None
    )

    assert target == NumberedForkPullRequest(FORK_PULL_REQUEST)
    assert target.find(RecordedGitHubClient()) == FORK_PULL_REQUEST


def test_a_branch_given_without_a_number_names_its_open_pull_request():
    target = ForkPullRequestTarget.from_command_line(FORK, None, Example.BRANCH)

    assert target == OpenPullRequestOfBranch(Branch(FORK, Example.BRANCH))


def test_a_branch_names_its_open_pull_request():
    path = FORK.open_pull_requests_from_branch_path(Example.BRANCH)
    github = RecordedGitHubClient(
        pages={path: [[{"number": FORK_PULL_REQUEST.number}]]}
    )

    target = OpenPullRequestOfBranch(Branch(FORK, Example.BRANCH))

    assert target.find(github) == FORK_PULL_REQUEST


def test_a_branch_without_an_open_pull_request_is_refused_by_name():
    path = FORK.open_pull_requests_from_branch_path(Example.BRANCH)
    github = RecordedGitHubClient(pages={path: [[]]})
    branch = Branch(FORK, Example.BRANCH)

    with pytest.raises(ForkPullRequestNotFound) as raised:
        OpenPullRequestOfBranch(branch).find(github)

    assert raised.value.branch == branch


def test_a_target_naming_neither_a_number_nor_a_branch_is_refused():
    with pytest.raises(ForkPullRequestNotFound) as raised:
        ForkPullRequestTarget.from_command_line(FORK, None, None)

    assert raised.value.branch is None


# %% the run publishing it


def fork_pull_request_commented(*comments: str) -> RecordedGitHubClient:
    """
    :param comments: The bodies of the comments already on the fork pull request.
    :return: A fork whose pull request is opened from the recorded branch.
    """
    return RecordedGitHubClient(
        responses={
            FORK.pull_request_path(FORK_PULL_REQUEST.number): (
                RecordedRestResponse.PULL_REQUEST.load()
            )
        },
        pages={
            FORK.issue_comments_path(FORK_PULL_REQUEST.number): [
                [
                    {
                        "id": identifier,
                        "body": body,
                        "updated_at": "2026-12-05T10:00:00Z",
                        "html_url": FORK_PULL_REQUEST.url,
                    }
                    for identifier, body in enumerate(comments, start=1)
                ]
            ]
        },
    )


def contributed_upstream() -> ReplayingClient:
    """:return: An upstream holding the recorded pull request opened from the branch."""
    return ReplayingClient(
        [
            RecordedResponse.BRANCH_PULL_REQUESTS.load(),
            RecordedResponse.PULL_REQUEST_PAGE_ONE.load(),
            RecordedResponse.PULL_REQUEST_PAGE_TWO.load(),
        ]
    )


def failed_jobs() -> ReplayingJobOutputReader:
    """:return: Jobs whose logs this credential may read."""
    return ReplayingJobOutputReader(
        logs={failing_job_identifier(): RecordedJobLog.FAILED_JOB.load()}
    )


def publication(
    github: RecordedGitHubClient, upstream: ReplayingClient
) -> MirrorPublication:
    """:return: The run mirroring :data:`REFRESH`."""
    return MirrorPublication(FORK, REFRESH, RUN, github, upstream, failed_jobs())


def the_direct_report() -> str:
    """:return: The report a direct read of the recorded pull request renders."""
    reader = UpstreamPullRequestReader(
        ReplayingClient(
            [
                RecordedResponse.PULL_REQUEST_PAGE_ONE.load(),
                RecordedResponse.PULL_REQUEST_PAGE_TWO.load(),
            ]
        ),
        UPSTREAM,
        Example.FORK_OWNER,
    )
    return UpstreamReadRequest(
        UPSTREAM,
        Example.FORK_OWNER,
        RECORDED_PULL_REQUEST_NUMBER,
        None,
        failure_logs=True,
    ).report(reader, failed_jobs(), include_resolved=False)


def test_the_first_run_posts_the_upstream_report_with_its_failure_logs():
    github = fork_pull_request_commented()

    post = publication(github, contributed_upstream()).publish()

    assert post.report == the_direct_report()
    assert github.writes == [IssueComment(FORK, FORK_PULL_REQUEST.number, post)]


def test_the_comment_names_the_run_and_the_fork_branch_s_commit():
    pull_request = RecordedRestResponse.PULL_REQUEST.load()

    post = publication(fork_pull_request_commented(), contributed_upstream()).publish()

    assert post.mirrored == (
        f"By [run {RUN}]({FORK.workflow_run_url(RUN)}), "
        f"at `{pull_request['head']['sha']}` of `{pull_request['head']['ref']}`."
    )


def test_a_later_run_edits_the_comment_in_place():
    earlier = UpstreamReviewsPost(mirrored="By run 6.", report="Earlier.")
    github = fork_pull_request_commented("Unrelated.", earlier.markdown)

    post = publication(github, contributed_upstream()).publish()

    assert github.writes == [IssueCommentEdit(FORK, 2, post)]


def test_a_branch_never_contributed_has_nothing_mirrored():
    github = fork_pull_request_commented()
    upstream = ReplayingClient([RecordedResponse.BRANCH_PULL_REQUESTS_NONE.load()])

    assert publication(github, upstream).publish() is None
    assert github.writes == []


# %% the refreshes a session pushes


def refreshes(fork: Fork) -> MirrorRefreshes:
    """:return: The refreshes of the bare fork's mirror."""
    return MirrorRefreshes(FORK, fork.branch, UPSTREAM)


def refresh_files(
    fork: Fork, fork_pull_request: PullRequestReference
) -> dict[str, str]:
    """:return: Every file on the pull request's refresh branch, by path."""
    branch = ActionBranch.for_refresh(fork_pull_request)
    names = git(fork.remote, "ls-tree", "-r", "--name-only", branch).split()
    return {name: git(fork.remote, "show", f"{branch}:{name}") for name in names}


def test_a_refresh_is_pushed_on_its_pull_request_s_branch_beside_the_workflows(fork):
    installation = ActionInstallation(BRANCH_OR_TAG)
    installation.install(fork.branch)

    pushed = refreshes(fork).send([FORK_PULL_REQUEST])

    files = refresh_files(fork, FORK_PULL_REQUEST)
    assert (
        MirrorRefresh.from_json(
            json.loads(files.pop(ActionFile.REFRESH)), HasRepository(FORK)
        )
        == REFRESH
    )
    assert files == installation.files
    assert pushed == {
        FORK_PULL_REQUEST: git(
            fork.remote, "rev-parse", ActionBranch.for_refresh(FORK_PULL_REQUEST)
        )
    }


def test_a_refresh_leaves_the_action_branch_as_installed(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    installed = git(fork.remote, "rev-parse", ActionBranch.NAME)

    refreshes(fork).send([FORK_PULL_REQUEST])

    assert git(fork.remote, "rev-parse", ActionBranch.NAME) == installed


def test_a_new_refresh_replaces_one_still_on_the_branch(fork, monkeypatch):
    """
    The run of the earlier refresh may not have deleted its branch yet.
    """
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    monkeypatch.setenv(GitVariable.COMMITTER_DATE, "2000-01-01T00:00:00Z")
    first = refreshes(fork).send([FORK_PULL_REQUEST])
    monkeypatch.delenv(GitVariable.COMMITTER_DATE)

    second = refreshes(fork).send([FORK_PULL_REQUEST])

    assert second[FORK_PULL_REQUEST] != first[FORK_PULL_REQUEST]
    assert (
        git(fork.remote, "rev-parse", ActionBranch.for_refresh(FORK_PULL_REQUEST))
        == second[FORK_PULL_REQUEST]
    )


def test_each_pull_request_is_refreshed_once_on_a_branch_of_its_own(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)

    pushed = refreshes(fork).send(
        [FORK_PULL_REQUEST, OTHER_FORK_PULL_REQUEST, FORK_PULL_REQUEST]
    )

    assert list(pushed) == [FORK_PULL_REQUEST, OTHER_FORK_PULL_REQUEST]
    assert {
        ActionBranch.for_refresh(FORK_PULL_REQUEST),
        ActionBranch.for_refresh(OTHER_FORK_PULL_REQUEST),
    } <= set(fork.branches())


def test_a_fork_without_the_action_is_sent_no_refresh(fork):
    assert refreshes(fork).send([FORK_PULL_REQUEST]) == {}
    assert fork.branches() == ["main"]


def test_an_action_installed_before_the_mirror_is_sent_no_refresh(fork):
    installation = ActionInstallation(BRANCH_OR_TAG)
    fork.branch.write(
        {
            path: text
            for path, text in installation.files.items()
            if path is not ActionFile.MIRROR_WORKFLOW
        },
        "Install the Action before the mirror",
    )

    assert refreshes(fork).send([FORK_PULL_REQUEST]) == {}
    assert ActionBranch.for_refresh(FORK_PULL_REQUEST) not in fork.branches()


# %% the run a refresh starts


def test_the_run_started_for_the_refresh_is_found(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    commit = refreshes(fork).send([FORK_PULL_REQUEST])[FORK_PULL_REQUEST]
    runs = ListedRuns([run("another-commit", None), run(commit, None)])

    started = MirrorRunStart(refreshes(fork), FORK_PULL_REQUEST, runs).started_run(
        commit
    )

    assert started.web_url == FORK.workflow_run_url(7)


def test_a_refresh_no_run_started_for_is_given_up_on_after_twenty_seconds(
    fork, monkeypatch
):
    monkeypatch.setattr(
        basstler.upstream_reviews.mirror.refresh, "time", SteppedClock()
    )
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    commit = refreshes(fork).send([FORK_PULL_REQUEST])[FORK_PULL_REQUEST]
    start = MirrorRunStart(refreshes(fork), FORK_PULL_REQUEST, ListedRuns([]))

    with pytest.raises(ActionRunNotStarted) as raised:
        start.started_run(commit)

    assert raised.value.waited == start.start_allowance.total_seconds()


def test_refreshing_a_fork_without_the_mirror_says_how_to_install_it(fork, capsys):
    status = main(
        [
            "refresh",
            "--fork",
            str(FORK),
            "--upstream",
            str(UPSTREAM),
            "--pull-request",
            str(FORK_PULL_REQUEST.number),
            "--project-root",
            str(fork.clone),
        ]
    )

    assert status is MirrorExitCode.ACTION_UNAVAILABLE
    assert ActionBranch.install_command in capsys.readouterr().err
