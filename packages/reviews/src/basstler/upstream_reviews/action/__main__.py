#!/usr/bin/env python3
"""
Install the fork's own Action branch, and answer the requests pushed from it.

The fork carries :attr:`ActionBranch.NAME`, sharing no history with its other branches
and holding only the workflows calling basstler's reusable ones and a README. Stack
maintenance pushes a branch of its own from it under :attr:`ActionBranch.REQUESTS`,
carrying a request for the upstream's open pull requests; the push starts a run, which
commits its answer onto that branch and deletes requests no read waits for any more.

Commands::

    # once, and again after each basstler upgrade (basstler.setup.steps runs it)
    python -m basstler.upstream_reviews.action install --branch-or-tag vX.Y.Z
    # what check-setup.sh reports: missing, stale <branch or tag> or current
    python -m basstler.upstream_reviews.action status --branch-or-tag vX.Y.Z
    # on the runner: answer the request onto its branch, then prune abandoned ones
    python -m basstler.upstream_reviews.action run
"""

from __future__ import annotations

import argparse
import sys
from enum import StrEnum
from pathlib import Path

from basstler.exit_codes import ExitCode
from basstler.git.commands import GitCommandFailed, GitCommandRunner
from basstler.git.remote_branch import RemoteBranch
from basstler.github.remote import GitHubRemote
from basstler.standard_streams import StandardStreamHandler
from basstler.upstream_reviews.action.branch import (
    AbandonedRequests,
    ActionBranch,
    ActionFile,
    ActionInstallation,
)
from basstler.upstream_reviews.action.run import ActionRun

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""


# %% exit status


class ActionExitCode(ExitCode):
    """
    What a command's exit status tells the caller.
    """

    SUCCESS = 0
    """
    The command did what it was asked.
    """

    GIT_COMMAND_FAILED = 1
    """
    The fork refused a push or a fetch.
    """

    USAGE = 2
    """
    The wrong arguments.
    """


# %% command line


class ActionCommand(StrEnum):
    """
    The module's commands.
    """

    INSTALL = "install"
    """
    Write the Action branch, or bring it to this release.
    """

    STATUS = "status"
    """
    Print whether the Action branch is missing, stale or current.
    """

    RUN = "run"
    """
    On the runner: answer the request onto its branch, then delete abandoned requests.
    """


def _parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    """
    Parse the command line.

    :param argv: The arguments to parse, defaulting to the process's own.
    :return: The parsed arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--remote", default="origin", help="the fork's remote")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in (ActionCommand.INSTALL, ActionCommand.STATUS):
        subcommand = commands.add_parser(command)
        subcommand.add_argument(
            "--branch-or-tag",
            required=True,
            help="the basstler branch or release tag the workflow runs",
        )
    run = commands.add_parser(ActionCommand.RUN)
    run.add_argument("--request", type=Path, default=Path(ActionFile.REQUEST))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """
    Run one command.

    :param argv: The arguments to parse, defaulting to the process's own.
    :return: The process exit status.
    """
    arguments = _parse_arguments(argv)
    try:
        git = GitCommandRunner(arguments.project_root)
        if arguments.command == ActionCommand.RUN:
            ActionRun(arguments.request, git, arguments.remote).publish_answer()
            AbandonedRequests(git, arguments.remote).delete()
            return 0
        branch = RemoteBranch(GitHubRemote(git, arguments.remote), ActionBranch.NAME)
        if arguments.command == ActionCommand.INSTALL:
            installation = ActionInstallation(arguments.branch_or_tag)
            changed = installation.install(branch)
            logger.info(
                f"{ActionBranch.NAME} on {branch.repository.description} "
                f"{'now runs' if changed else 'already runs'} basstler {arguments.branch_or_tag}"
            )
            return 0
        state, installed = ActionInstallation(arguments.branch_or_tag).state(branch)
        logger.info(f"{state} {installed}" if installed else state)
    except GitCommandFailed as failure:
        logger.error(failure)
        return ActionExitCode.GIT_COMMAND_FAILED
    return ActionExitCode.SUCCESS


if __name__ == "__main__":
    sys.exit(main())
