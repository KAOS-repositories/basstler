"""
Tests for the fork's own Action branch: installing it, and sending a request on it and
collecting the answer.

The session's side runs against a real git remote - a bare repository standing in for
the fork - so installing, requesting and collecting an answer are exercised as git
commands.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest

import basstler.upstream_reviews.action.__main__
import basstler.upstream_reviews.action.read
import basstler.upstream_reviews.mirror.__main__
from basstler.git.remote_branch import RemoteBranch
from basstler.git.environment import GitVariable
from basstler.git.commands import GitCommandRunner
from basstler.github.remote import GitHubRemote
from basstler.github.basstler_project import BasstlerWorkflowInput
from basstler.github.workflows import TriggerEvent
from basstler.github.client import GitHubReader
from basstler.github.credential import CredentialProvider
from basstler.github.exceptions import GitHubRequestFailed
from basstler.github.repository import Repository
from basstler.github.run_listing import RunListing
from basstler.locations import PackageLocation
from basstler.upstream_reviews.action.__main__ import (
    ActionCommand,
    main,
)
from basstler.upstream_reviews.action.branch import (
    AbandonedRequests,
    ActionBranch,
    ActionFile,
    ActionInstallation,
    BasstlerSource,
    InstallationState,
)
from basstler.upstream_reviews.action.exchange import ActionAnswer
from basstler.upstream_reviews.action.open_pull_requests import (
    OpenPullRequestsAnswer,
    OpenPullRequestsRequest,
    UpstreamPullRequests,
)
from basstler.upstream_reviews.action.read import ActionRead
from basstler.upstream_reviews.environment import UpstreamReviewsVariable
from basstler.upstream_reviews.exceptions import (
    ActionNotInstalled,
    ActionResultMissing,
    ActionRunFailed,
    ActionRunNotStarted,
)

from basstler_testing.constants.paths import RepositoryLocation
from basstler_testing.plugin_manifest import PluginSource
from basstler_testing.release_workflow import plugin_release_branch, release_branch
from .test_command_line import (
    UPSTREAM,
    Example,
)

BRANCH_OR_TAG = "v9.9.9"
"""
The release the tests install.
"""

REQUEST_IDENTIFIER = "0123456789abcdef"
"""
The request every read here makes.
"""

OTHER_REQUEST_IDENTIFIER = "fedcba9876543210"
"""
A second request, made at the same time as the first.
"""

FORK = Repository(Example.FORK_OWNER, Example.UPSTREAM_NAME)
"""
The fork the bare remote stands in for.
"""


def a_request(identifier: str = REQUEST_IDENTIFIER) -> OpenPullRequestsRequest:
    """:return: A request for the upstream's pull requests opened from the fork."""
    return OpenPullRequestsRequest(identifier, UPSTREAM, FORK)


def an_answer(identifier: str = REQUEST_IDENTIFIER) -> OpenPullRequestsAnswer:
    """:return: The answer to the request with *identifier*, naming no pull request."""
    return OpenPullRequestsAnswer(identifier, UpstreamPullRequests(FORK, {}))


# %% the workflows


def test_the_caller_runs_the_release_it_names_on_pushes_of_a_request():
    """
    The caller calls the reusable workflow at the release, installs that release, and
    runs on pushes of a request branch.
    """
    workflow = ActionInstallation(BRANCH_OR_TAG).workflow

    assert (
        f"{BasstlerSource.REPOSITORY}/{BasstlerSource.REUSABLE_WORKFLOW}@{BRANCH_OR_TAG}"
        in workflow
    )
    assert (
        ActionInstallation.branch_or_tag_line.search(workflow)[
            BasstlerWorkflowInput.BRANCH_OR_TAG
        ]
        == BRANCH_OR_TAG
    )
    assert f'branches: ["{ActionBranch.REQUESTS}/**"]' in workflow


def test_concurrent_requests_are_never_queued_behind_or_cancelled_by_each_other():
    """
    A concurrency group keeps one pending run and cancels the rest, so neither the
    caller nor the reusable workflow may declare one.
    """
    reusable = (
        PackageLocation.SOURCE_TREE / BasstlerSource.REUSABLE_WORKFLOW
    ).read_text(encoding="utf-8")

    assert "concurrency" not in ActionInstallation(BRANCH_OR_TAG).workflow
    assert "concurrency" not in reusable


def test_the_caller_workflow_is_rendered_without_html_escaping():
    """
    A release name with HTML's special characters reaches the workflow as written.
    """
    workflow = ActionInstallation("tag&<name>").workflow

    assert (
        ActionInstallation.branch_or_tag_line.search(workflow)[
            BasstlerWorkflowInput.BRANCH_OR_TAG
        ]
        == "tag&<name>"
    )


def test_the_mirror_runs_the_release_it_names_on_pushes_of_a_refresh():
    workflow = ActionInstallation(BRANCH_OR_TAG).mirror_workflow

    assert (
        f"{BasstlerSource.REPOSITORY}/{BasstlerSource.MIRROR_REUSABLE_WORKFLOW}"
        f"@{BRANCH_OR_TAG}" in workflow
    )
    assert (
        ActionInstallation.branch_or_tag_line.search(workflow)[
            BasstlerWorkflowInput.BRANCH_OR_TAG
        ]
        == BRANCH_OR_TAG
    )
    assert f'branches: ["{ActionBranch.REFRESHES}/**"]' in workflow


def test_a_newer_refresh_of_a_pull_request_cancels_the_run_of_the_older_one():
    """
    Each fork pull request has its own refresh branch, so grouping runs by the pushed
    branch cancels only an older refresh of the same pull request.
    """
    workflow = ActionInstallation(BRANCH_OR_TAG).mirror_workflow

    assert "group: upstream-reviews-mirror-${{ github.ref }}" in workflow
    assert "cancel-in-progress: true" in workflow


def test_deleting_a_refresh_branch_starts_no_mirror_run():
    """
    The run deletes its own refresh branch, which is a push of that branch too.
    """
    workflow = ActionInstallation(BRANCH_OR_TAG).mirror_workflow

    assert "if: ${{ !github.event.deleted }}" in workflow


def test_the_mirror_passes_the_optional_upstream_read_token_on():
    workflow = ActionInstallation(BRANCH_OR_TAG).mirror_workflow

    assert (
        "upstream_read_token: ${{ secrets."
        f"{UpstreamReviewsVariable.UPSTREAM_READ_TOKEN}"
        " }}" in workflow
    )


def test_the_mirror_s_reusable_workflow_publishes_through_the_mirror_module():
    reusable = (
        PackageLocation.SOURCE_TREE / BasstlerSource.MIRROR_REUSABLE_WORKFLOW
    ).read_text(encoding="utf-8")

    command_path = basstler.upstream_reviews.mirror.__main__.__package__
    assert f"python -m {command_path} publish" in reusable
    assert TriggerEvent.WORKFLOW_CALL in reusable
    assert (
        f"{UpstreamReviewsVariable.UPSTREAM_READ_TOKEN}: "
        "${{ secrets.upstream_read_token }}" in reusable
    )


def test_the_reusable_workflow_runs_this_module():
    reusable = (
        PackageLocation.SOURCE_TREE / BasstlerSource.REUSABLE_WORKFLOW
    ).read_text(encoding="utf-8")

    command_path = basstler.upstream_reviews.action.__main__.__package__
    assert f"python -m {command_path} {ActionCommand.RUN}" in reusable
    assert TriggerEvent.WORKFLOW_CALL in reusable


# %% the branch


@dataclass(frozen=True)
class Fork:
    """
    A clone of a fork, and the bare repository standing in for it.
    """

    clone: Path
    remote: Path

    @property
    def branch(self) -> RemoteBranch[GitHubRemote]:
        """:return: The Action branch on the fork."""
        return RemoteBranch(
            GitHubRemote(GitCommandRunner(self.clone), "origin"), ActionBranch.NAME
        )

    def files(self) -> dict[str, str]:
        """:return: Every file on the remote's Action branch, by path, without its
        final newline as the branch is written."""
        names = git(
            self.remote, "ls-tree", "-r", "--name-only", ActionBranch.NAME
        ).split()
        return {
            name: git(self.remote, "show", f"{ActionBranch.NAME}:{name}")
            for name in names
        }

    def request_branch(
        self, identifier: str = REQUEST_IDENTIFIER
    ) -> RemoteBranch[GitHubRemote]:
        """:return: The branch of the request with *identifier*."""
        return RemoteBranch(
            GitHubRemote(GitCommandRunner(self.clone), "origin"),
            ActionBranch.for_request(identifier),
        )

    def request_files(self, identifier: str = REQUEST_IDENTIFIER) -> dict[str, str]:
        """:return: Every file on the request's branch, by path."""
        branch = ActionBranch.for_request(identifier)
        names = git(self.remote, "ls-tree", "-r", "--name-only", branch).split()
        return {name: git(self.remote, "show", f"{branch}:{name}") for name in names}

    def branches(self) -> list[str]:
        """:return: Every branch on the remote."""
        return git(
            self.remote, "for-each-ref", "--format=%(refname:short)", "refs/heads"
        ).split()

    def answer(self, result: ActionAnswer) -> None:
        """
        Commit an answer onto its request's branch, as the run does.
        """
        self.request_branch(result.request_identifier).write(
            {ActionFile.RESULT: result},
            ActionBranch.request_commit_message("Answer", result.request_identifier),
        )


def git(directory: Path, *arguments: str) -> str:
    """:return: What git printed in *directory*, stripped."""
    return subprocess.run(
        ["git", *arguments],
        cwd=directory,
        check=True,
        capture_output=True,
        encoding="utf-8",
    ).stdout.strip()


def test_installing_writes_only_the_workflows_and_readme_on_their_own_branch(fork):
    installation = ActionInstallation(BRANCH_OR_TAG)

    assert installation.install(fork.branch)

    assert fork.files() == installation.files
    assert git(fork.remote, "ls-tree", "--name-only", "main") == "project.txt"
    assert git(fork.remote, "rev-list", "--count", ActionBranch.NAME) == "1"


def test_installing_again_pushes_nothing(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    tip = git(fork.remote, "rev-parse", ActionBranch.NAME)

    assert not ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    assert git(fork.remote, "rev-parse", ActionBranch.NAME) == tip


def test_the_state_is_missing_then_current_then_stale(fork):
    installation = ActionInstallation(BRANCH_OR_TAG)

    assert installation.state(fork.branch) == (InstallationState.MISSING, None)
    installation.install(fork.branch)
    assert installation.state(fork.branch) == (InstallationState.CURRENT, BRANCH_OR_TAG)
    assert ActionInstallation("v10.0.0").state(fork.branch) == (
        InstallationState.STALE,
        BRANCH_OR_TAG,
    )


def test_a_branch_installed_before_the_mirror_is_stale_and_installing_adds_it(fork):
    installation = ActionInstallation(BRANCH_OR_TAG)
    without_mirror = {
        path: text
        for path, text in installation.files.items()
        if path is not ActionFile.MIRROR_WORKFLOW
    }
    fork.branch.write(without_mirror, "Install the Action before the mirror")

    assert installation.state(fork.branch) == (InstallationState.STALE, BRANCH_OR_TAG)
    assert installation.install(fork.branch)
    assert fork.files() == installation.files


def test_a_request_leaves_the_action_branch_as_installed(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    installed = git(fork.remote, "rev-parse", ActionBranch.NAME)

    ActionRead(fork.branch, a_request()).send()

    assert git(fork.remote, "rev-parse", ActionBranch.NAME) == installed


def test_a_request_is_pushed_on_its_own_branch_beside_the_workflow(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)

    ActionRead(fork.branch, a_request()).send()

    files = fork.request_files()
    sent = OpenPullRequestsRequest.from_json(json.loads(files[ActionFile.REQUEST]))
    assert sent == a_request()
    assert files[ActionFile.WORKFLOW] == ActionInstallation(BRANCH_OR_TAG).workflow


def test_a_request_to_a_fork_without_the_action_is_refused(fork):
    with pytest.raises(ActionNotInstalled, match="install-upstream-reviews-action"):
        ActionRead(fork.branch, a_request()).send()


def test_the_result_answering_the_request_is_collected(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    ActionRead(fork.branch, a_request()).send()
    fork.answer(an_answer())

    result = ActionRead(fork.branch, a_request()).wait(timeout=0)

    assert result == an_answer()


def test_collecting_a_result_leaves_its_branch_to_the_run_s_pruning(fork):
    """
    A cloud session's proxy refuses to delete a remote branch, so the session never
    tries; the run deletes the branch once it is abandoned.
    """
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    read = ActionRead(fork.branch, a_request())
    read.send()
    fork.answer(an_answer())

    read.wait(timeout=0)

    assert read.request_branch.name in fork.branches()


def test_concurrent_requests_each_collect_their_own_result(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    reads = [
        ActionRead(fork.branch, read)
        for read in (a_request(), a_request(OTHER_REQUEST_IDENTIFIER))
    ]
    for read in reads:
        read.send()
    for read in reversed(reads):
        fork.answer(an_answer(read.request.identifier))

    collected = [read.wait(timeout=0).request_identifier for read in reads]

    assert collected == [REQUEST_IDENTIFIER, OTHER_REQUEST_IDENTIFIER]


def sent_long_ago(fork: Fork, monkeypatch) -> ActionRead:
    """:return: A read whose request was pushed long before any read still waits."""
    monkeypatch.setenv(GitVariable.COMMITTER_DATE, "2000-01-01T00:00:00Z")
    read = ActionRead(fork.branch, a_request(OTHER_REQUEST_IDENTIFIER))
    read.send()
    monkeypatch.delenv(GitVariable.COMMITTER_DATE)
    return read


def test_only_requests_older_than_the_longest_wait_are_deleted(fork, monkeypatch):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    sent_long_ago(fork, monkeypatch)
    waiting_read = ActionRead(fork.branch, a_request())
    waiting_read.send()

    AbandonedRequests(GitCommandRunner(fork.clone), "origin").delete()

    assert set(fork.branches()) == {
        "main",
        ActionBranch.NAME,
        waiting_read.request_branch.name,
    }


def test_an_old_branch_basstler_did_not_make_is_never_deleted(fork, monkeypatch):
    """
    A branch a person made under the request branches' prefix carries no request trailer
    naming it, so pruning leaves it however old it is.
    """
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    monkeypatch.setenv(GitVariable.COMMITTER_DATE, "2000-01-01T00:00:00Z")
    handmade = fork.request_branch(OTHER_REQUEST_IDENTIFIER)
    handmade.write({"notes.md": "mine"}, "My own notes")

    AbandonedRequests(GitCommandRunner(fork.clone), "origin").delete()

    assert handmade.name in fork.branches()


def test_deleting_with_no_abandoned_requests_pushes_nothing(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)

    assert AbandonedRequests(GitCommandRunner(fork.clone), "origin").delete() == []


def test_a_result_answering_another_request_is_not_collected(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    fork.answer(an_answer(OTHER_REQUEST_IDENTIFIER))

    with pytest.raises(ActionResultMissing) as raised:
        ActionRead(fork.branch, a_request()).wait(timeout=0)

    assert f"{FORK.url}/actions" in str(raised.value)
    assert "disabled" in str(raised.value)


def test_a_result_left_on_the_action_branch_is_not_collected_for_a_new_request(fork):
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    fork.branch.write(
        {
            ActionFile.RESULT: OpenPullRequestsAnswer(
                OTHER_REQUEST_IDENTIFIER, UpstreamPullRequests(FORK, {})
            )
        },
        ActionBranch.request_commit_message("Answer", OTHER_REQUEST_IDENTIFIER),
    )
    read = ActionRead(fork.branch, a_request())
    read.send()

    with pytest.raises(ActionResultMissing):
        read.wait(timeout=0)


@dataclass
class ListedRuns(GitHubReader):
    """
    Answers the fork's run listing with the given runs.
    """

    runs: list[dict[str, Any]] | None
    """
    The listed runs, ``None`` to be refused as a credential without access is.
    """

    paths: list[str] = field(default_factory=list)
    """
    Every path asked for.
    """

    def get(self, path: str) -> Any:
        """:return: The listing."""
        self.paths.append(path)
        if self.runs is None:
            raise GitHubRequestFailed(
                status=HTTPStatus.FORBIDDEN,
                detail="",
                method="GET",
                path=path,
                credential_origin=CredentialProvider.CALLER,
            )
        return {"workflow_runs": self.runs}

    def get_pages(self, path: str) -> list[Any]:
        """:return: The listing, as its one page."""
        return [self.get(path)]


def run(commit: str, conclusion: str | None) -> dict[str, Any]:
    """:return: One listed run of the fork's workflow."""
    return {
        "id": 7,
        "head_sha": commit,
        "conclusion": conclusion,
        "html_url": FORK.workflow_run_url(7),
        "path": ActionFile.WORKFLOW,
        "created_at": "2026-11-08T00:00:00Z",
    }


def waiting(fork: Fork, runs: ListedRuns) -> tuple[ActionRead, str]:
    """:return: A read whose request was pushed, looking for its run at once."""
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    read = ActionRead(
        fork.branch, a_request(), runs, poll_interval=0, start_allowance=0
    )
    return read, read.send()


def test_a_request_no_run_started_for_says_actions_are_disabled(fork):
    read, commit = waiting(fork, ListedRuns([run("another-commit", "success")]))

    with pytest.raises(ActionRunNotStarted, match=f"{FORK.url}/actions"):
        read.wait(timeout=60, commit=commit)


@dataclass
class SteppedClock:
    """
    Stands in for the ``time`` module: sleeping advances it, so a wait takes no real
    time.
    """

    now: float = 0.0
    """
    The seconds passed since the wait began.
    """

    def monotonic(self) -> float:
        """:return: The seconds passed."""
        return self.now

    def sleep(self, seconds: float) -> None:
        """
        Advance the clock instead of waiting.

        :param seconds: How long the wait would sleep.
        """
        self.now += seconds


def test_a_request_no_run_started_for_is_given_up_on_after_twenty_seconds(
    fork, monkeypatch
):
    monkeypatch.setattr(basstler.upstream_reviews.action.read, "time", SteppedClock())
    ActionInstallation(BRANCH_OR_TAG).install(fork.branch)
    read = ActionRead(fork.branch, a_request(), ListedRuns([]))

    with pytest.raises(ActionRunNotStarted) as raised:
        read.wait(timeout=480, commit=read.send())

    assert raised.value.waited == 20


def test_the_runs_are_listed_on_the_request_s_branch_alone(fork):
    """
    Looking for a request's run lists the fork's runs on the request's branch only.
    """
    runs = ListedRuns([])
    read, commit = waiting(fork, runs)

    with pytest.raises(ActionRunNotStarted):
        read.wait(timeout=60, commit=commit)

    request_branch = ActionBranch.for_request(REQUEST_IDENTIFIER)
    assert runs.paths == [RunListing.path(FORK, request_branch)]


def test_a_run_that_failed_without_a_result_is_reported_with_its_page(fork):
    runs = ListedRuns([])
    read, commit = waiting(fork, runs)
    runs.runs = [run(commit, "failure")]

    with pytest.raises(ActionRunFailed, match="actions/runs/7"):
        read.wait(timeout=60, commit=commit)


def test_a_run_still_going_is_waited_for(fork):
    runs = ListedRuns([])
    read, commit = waiting(fork, runs)
    runs.runs = [run(commit, None)]

    with pytest.raises(ActionResultMissing):
        read.wait(timeout=0, commit=commit)


def test_runs_that_cannot_be_listed_leave_the_wait_to_the_result(fork):
    read, commit = waiting(fork, ListedRuns(None))

    with pytest.raises(ActionResultMissing):
        read.wait(timeout=0, commit=commit)


def test_a_result_is_collected_even_if_its_run_failed_afterwards(fork):
    runs = ListedRuns([])
    read, commit = waiting(fork, runs)
    runs.runs = [run(commit, "failure")]
    fork.answer(an_answer())

    assert read.wait(timeout=60, commit=commit).request_identifier == REQUEST_IDENTIFIER


def test_the_fork_is_named_by_its_remote(fork):
    assert fork.branch.repository.github_repository == FORK


def test_status_prints_the_state_and_the_installed_release(fork, capsys):
    arguments = [
        "--project-root",
        str(fork.clone),
        "status",
        "--branch-or-tag",
        BRANCH_OR_TAG,
    ]
    main(arguments)
    main(
        ["--project-root", str(fork.clone), "install", "--branch-or-tag", BRANCH_OR_TAG]
    )
    capsys.readouterr()

    main(arguments)
    main(["--project-root", str(fork.clone), "status", "--branch-or-tag", "v10.0.0"])

    assert capsys.readouterr().out.split("\n")[:2] == [
        f"{InstallationState.CURRENT} {BRANCH_OR_TAG}",
        f"{InstallationState.STALE} {BRANCH_OR_TAG}",
    ]


def test_the_shell_configuration_names_the_same_branch():
    configuration = (
        RepositoryLocation.HOOKS / "resolve-personal-notes-config.sh"
    ).read_text(encoding="utf-8")

    assert f'UPSTREAM_REVIEWS_ACTION_BRANCH="{ActionBranch.NAME}"' in configuration


# %% where the plugin is released from


def test_the_marketplace_serves_the_plugin_from_the_plugin_release_branch():
    """
    The marketplace serves the plugin from the branch the release moves the plugin to.
    """
    source = PluginSource.of_this_marketplace()

    assert source == PluginSource(
        repository=BasstlerSource.REPOSITORY, ref=plugin_release_branch()
    )


def test_the_latest_release_is_read_from_the_release_branch():
    """
    The latest release is read from the branch the release moves to its tag.
    """
    assert BasstlerSource.LATEST_RELEASE == release_branch()
