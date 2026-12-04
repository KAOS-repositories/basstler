"""
The ``basstler plan-tracking-issue`` command: opening a plan's tracking issue.
"""

from __future__ import annotations

from pathlib import Path

from cyclopts import App

from basstler.basstler_command import BasstlerCommand
from basstler.class_property import classproperty
from basstler.exit_codes import ExitCode
from basstler.github.client import GitHubRestClient
from basstler.plan.tracking_issue import PlanTrackingIssue
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

# %% the command


class PlanTrackingIssueCommand(BasstlerCommand):
    """
    The ``basstler plan-tracking-issue`` command group and its commands, by name.
    """

    @classproperty
    def group(cls) -> str:
        """:return: The word invoking the command group."""
        return "plan-tracking-issue"

    OPEN = "open"
    """
    Open a plan's tracking issue and record it in the plan.
    """


class PlanTrackingIssueExitCode(ExitCode):
    """
    What a ``basstler plan-tracking-issue`` command's exit status tells its caller.
    """

    SUCCESS = 0
    """
    The command did what it was asked; a failure raises instead.
    """


plan_tracking_issue_app = App(
    name=PlanTrackingIssueCommand.group,
    help="Open a plan's tracking issue.",
)
"""
The ``plan-tracking-issue`` command group.
"""


@plan_tracking_issue_app.command(name=PlanTrackingIssueCommand.OPEN)
def open_tracking_issue(plan: str, *, plan_page: str) -> PlanTrackingIssueExitCode:
    """
    Open ``[plan-tracking] <plan>`` on the plan's default repository, or take its open
    one, record its number as the plan's ``tracking_issue`` on the notes branch, then
    print its address.

    :param plan: The plan's id.
    :param plan_page: The address of the plan's page on the plan site.
    :raises TrackingIssueAlreadyRecordedError: If the plan already records one.
    """
    opened = PlanTrackingIssue(
        plan_identifier=plan, plan_page=plan_page
    ).open_and_record(GitHubRestClient(), Path.cwd())
    logger.info(opened.url)
    return PlanTrackingIssueExitCode.SUCCESS


if __name__ == "__main__":
    plan_tracking_issue_app()
