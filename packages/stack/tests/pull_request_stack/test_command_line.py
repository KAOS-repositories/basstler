"""
Tests for the ``basstler stack`` commands.
"""

from __future__ import annotations

import json

import pytest
from cyclopts import CycloptsError
from krrood.adapters.json_serializer import from_json, to_json

import basstler.pull_request_stack.command_line
from basstler.exit_codes import StackExitCode
from basstler.pull_request_stack.command_line import stack_app
from basstler.pull_request_stack.command_names import StackCommand
from basstler.pull_request_stack.reader import PullRequestStackReader

from basstler_testing.constants.stack import StackBranch
from basstler_testing.fork_checkout import ForkCheckout
from basstler_testing.github.recorded_client import RecordedGitHubClient

from .listed_pull_requests import STACK_REPOSITORY, ListedPullRequests, stack_branch

# %% running a command against recorded pull requests


def run_command(
    monkeypatch: pytest.MonkeyPatch, client: RecordedGitHubClient, *tokens: str
) -> object:
    """
    Run a ``basstler stack`` command reading GitHub through *client*.

    :param monkeypatch: The test's patcher, which stands *client* in for GitHub's.
    :param client: The client the command reads and writes through.
    :param tokens: The command and its arguments after ``basstler stack``.
    :return: What the command returned.
    """
    monkeypatch.setattr(
        basstler.pull_request_stack.command_line, "GitHubRestClient", lambda: client
    )
    return stack_app(list(tokens), result_action="return_value", exit_on_error=False)


def a_chain() -> ListedPullRequests:
    """
    :return: The pull requests of ``engine`` and ``engine-ui`` on it.
    """
    listed = ListedPullRequests()
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    listed.open(StackBranch.ENGINE_UI, StackBranch.ENGINE)
    return listed


# %% show


def test_show_prints_the_stack_a_branch_belongs_to(monkeypatch, capsys):
    """
    The overview is printed as JSON.
    """
    listed = a_chain()
    expected = PullRequestStackReader(listed.client(), STACK_REPOSITORY)

    run_command(
        monkeypatch,
        listed.client(),
        StackCommand.SHOW,
        StackBranch.ENGINE_UI,
        "--repository",
        STACK_REPOSITORY.full_name,
    )

    assert json.loads(capsys.readouterr().out) == to_json(
        expected.read_from_branch(stack_branch(StackBranch.ENGINE_UI))
    )


def test_show_reads_the_stack_a_pull_request_belongs_to(monkeypatch, capsys):
    """
    A pull request number names the stack as its branch does.
    """
    listed = a_chain()
    expected = PullRequestStackReader(listed.client(), STACK_REPOSITORY)

    run_command(
        monkeypatch,
        listed.client(),
        StackCommand.SHOW,
        "--pull-request",
        str(listed.pull_requests[0].number),
        "--repository",
        STACK_REPOSITORY.full_name,
    )

    assert json.loads(capsys.readouterr().out) == to_json(
        expected.read_from_branch(stack_branch(StackBranch.ENGINE))
    )


def test_show_prints_a_stack_that_reads_back_as_the_same_stack(monkeypatch, capsys):
    """
    The printed stack is read back into a stack written exactly as printed.
    """
    run_command(
        monkeypatch,
        a_chain().client(),
        StackCommand.SHOW,
        StackBranch.ENGINE_UI,
        "--repository",
        STACK_REPOSITORY.full_name,
    )
    printed = json.loads(capsys.readouterr().out)

    assert to_json(from_json(printed)) == printed


@pytest.mark.parametrize(
    "stack_name",
    [[], [StackBranch.ENGINE_UI, "--pull-request", "1"]],
    ids=["neither", "both"],
)
def test_a_stack_is_named_by_a_branch_or_a_pull_request_alone(monkeypatch, stack_name):
    """
    Naming the stack twice, or not at all, is a usage error.
    """
    with pytest.raises(CycloptsError):
        run_command(
            monkeypatch,
            a_chain().client(),
            StackCommand.SHOW,
            *stack_name,
            "--repository",
            STACK_REPOSITORY.full_name,
        )


# %% restack


def test_restack_exits_needing_attention_when_a_branch_is_left_behind(
    monkeypatch, fork_checkout: ForkCheckout
):
    """
    A conflict is the caller's to resolve, so the exit status says so.
    """
    listed = ListedPullRequests()
    fork_checkout.branch_from(StackBranch.ENGINE, StackBranch.BASE)
    fork_checkout.commit_on(StackBranch.ENGINE, "a-shared-file", "the branch's line\n")
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    fork_checkout.commit_on(StackBranch.BASE, "a-shared-file", "the root's line\n")
    monkeypatch.chdir(fork_checkout.project_root)

    exit_code = run_command(
        monkeypatch, listed.client(), StackCommand.RESTACK, StackBranch.ENGINE
    )

    assert exit_code is StackExitCode.BRANCH_NEEDS_ATTENTION


def test_restack_succeeds_when_every_branch_builds_on_what_it_should(
    monkeypatch, fork_checkout: ForkCheckout
):
    """
    A restack leaving nothing behind exits successfully.
    """
    listed = ListedPullRequests()
    fork_checkout.branch_from(StackBranch.ENGINE, StackBranch.BASE)
    listed.open(StackBranch.ENGINE, StackBranch.BASE)
    fork_checkout.commit_on(StackBranch.BASE, "a-later-file", "the root moved\n")
    monkeypatch.chdir(fork_checkout.project_root)

    exit_code = run_command(
        monkeypatch, listed.client(), StackCommand.RESTACK, StackBranch.ENGINE
    )

    assert exit_code is StackExitCode.SUCCESS
