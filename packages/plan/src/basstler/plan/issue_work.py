"""
What a session working on a GitHub issue reads and writes: the issue's brief with its
discussion since the last session, its assignment, and a listing of the newest issues.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath
from typing import Annotated, Any

from cyclopts import App, Parameter

from basstler.exit_codes import ExitCode
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubClient, GitHubRestClient
from basstler.github.exceptions import MalformedIssueReferenceError
from basstler.github.issue import IssueRecord, PostedIssueComment, RecentIssues
from basstler.github.issue_reference import IssueReference
from basstler.github.repository import Repository
from basstler.github.repository_access import GitHubRepository
from basstler.json_model import JSONSerializable
from basstler.personal_notes.progress_notes import ProgressNotesFile
from basstler.plan.exceptions import (
    IssueAssignedElsewhereError,
    IssueIsPullRequestError,
)
from basstler.plan.item_bootstrap.documents import ProjectCheckout
from basstler.plan.item_mode import project_root
from basstler.plan.locations import PlanProjectLocation
from basstler.plan.work_routing import IssuePromptsOption
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""

# %% reports


class IssueWorkExitCode(ExitCode):
    """
    What an issue-work command's exit status tells the skill that ran it.
    """

    SUCCESS = 0
    """
    The command printed its report.
    """


@dataclass(frozen=True)
class IssueBrief(JSONSerializable):
    """
    An issue as a session works from it: its text, the open pull requests that mention
    it, and its comments since the last session.
    """

    issue: IssueRecord
    """
    The issue.
    """

    mentioning_pull_requests: tuple[IssueReference, ...]
    """
    The open pull requests that mention it, oldest mention first.
    """

    last_session: datetime | None
    """
    When the branch's progress note was last saved, ``None`` when it never was.
    """

    comments: tuple[PostedIssueComment, ...]
    """
    Its comments since :attr:`last_session`, every one when that is ``None``.
    """

    def to_json(self) -> dict[str, Any]:
        return {
            "issue": self.issue.to_json(),
            "mentioning_pull_requests": [
                mention.pull_request.url for mention in self.mentioning_pull_requests
            ],
            "comments_since": (
                self.last_session.isoformat() if self.last_session else None
            ),
            "comments": [comment.to_json() for comment in self.comments],
        }


@dataclass(frozen=True)
class IssueClaim(JSONSerializable):
    """
    An issue assigned to whoever works on it.
    """

    issue: IssueReference
    """
    The issue.
    """

    assignee: str
    """
    The login it is assigned to.
    """

    newly_assigned: bool
    """
    Whether this claim assigned it, rather than finding it assigned already.
    """

    def to_json(self) -> dict[str, Any]:
        return {
            "issue": self.issue.url,
            "assignee": self.assignee,
            "newly_assigned": self.newly_assigned,
        }


@dataclass(frozen=True)
class IssueSelection(JSONSerializable):
    """
    The issues a listing found.
    """

    issues: tuple[IssueRecord, ...]
    """
    The issues, in the listing's order.
    """

    def to_json(self) -> dict[str, Any]:
        return {"issues": [issue.to_json() for issue in self.issues]}


# %% the work


@dataclass(frozen=True)
class IssueWork:
    """
    Reading and claiming the issues of a checkout's repository, or of one a URL names.
    """

    checkout: ProjectCheckout
    """
    The checkout whose notes branch records the sessions, and whose ``origin`` names
    the repository a bare number belongs to.
    """

    client: GitHubClient
    """
    How GitHub is reached.
    """

    @property
    def repository(self) -> Repository:
        """
        The repository the checkout's ``origin`` names.
        """
        return Repository.from_configured_remote(
            GitCommandRunner(self.checkout.project_root)
        )

    def reference(self, text: str) -> IssueReference:
        """
        :param text: An issue as the user wrote it: ``#12``, ``12`` or its URL.
        :raises MalformedIssueReferenceError: If *text* names no issue.
        :return: The issue.
        """
        reference = IssueReference.from_text(text, self.repository)
        if reference is None:
            raise MalformedIssueReferenceError(text)
        return reference

    def repository_of(self, reference: IssueReference) -> GitHubRepository:
        """
        :param reference: An issue.
        :return: The calls on its repository.
        """
        return GitHubRepository(reference.repository, self.client)

    def last_session(self, branch: str) -> datetime | None:
        """
        :param branch: The branch a session worked on.
        :return: When its progress note was last saved on the notes branch, ``None``
            when it never was.
        """
        self.checkout.fetch_notes_branch()
        return self.checkout.notes_branch_change_time(
            PurePosixPath(PlanProjectLocation.PULL_REQUEST_PROGRESS)
            / f"{branch}{ProgressNotesFile.SUFFIX}"
        )

    def brief(self, reference: IssueReference, branch: str) -> IssueBrief:
        """
        :param reference: The issue.
        :param branch: The branch whose last session the comments are read since.
        :return: The issue as a session works from it.
        """
        repository = self.repository_of(reference)
        last_session = self.last_session(branch)
        return IssueBrief(
            issue=repository.issue(reference.number),
            mentioning_pull_requests=tuple(
                repository.pull_requests_mentioning(reference.number)
            ),
            last_session=last_session,
            comments=tuple(
                repository.issue_comments_since(reference.number, last_session)
            ),
        )

    def claim(self, reference: IssueReference) -> IssueClaim:
        """
        Assign the issue to the account GitHub is reached as, unless someone else has it.

        :param reference: The issue.
        :raises IssueIsPullRequestError: If the number is a pull request's.
        :raises IssueAssignedElsewhereError: If someone else is assigned to it.
        :return: Whom it is assigned to, and whether this assigned it.
        """
        repository = self.repository_of(reference)
        issue = repository.issue(reference.number)
        if issue.is_pull_request:
            raise IssueIsPullRequestError(reference)
        login = repository.authenticated_login()
        others = issue.assignee_logins - {login}
        if others:
            raise IssueAssignedElsewhereError(reference, tuple(sorted(others)))
        if login in issue.assignee_logins:
            return IssueClaim(reference, login, newly_assigned=False)
        repository.assign_issue(reference.number, login)
        return IssueClaim(reference, login, newly_assigned=True)

    def selection(self, recent: RecentIssues) -> IssueSelection:
        """
        :param recent: Which issues to list.
        :return: Those issues of the checkout's repository.
        """
        return IssueSelection(
            tuple(GitHubRepository(self.repository, self.client).recent_issues(recent))
        )


# %% the command line

issue_work_app = App(
    name="basstler.plan.issue_work",
    help="Read, claim and list GitHub issues for issue-driven work.",
)
"""
This module's command line.
"""


def issue_work() -> IssueWork:
    """
    :return: The issue work of the current checkout, reaching GitHub with the
        environment's credential.
    """
    return IssueWork(ProjectCheckout(project_root()), GitHubRestClient())


@issue_work_app.command(name="brief")
def print_brief(issue: str, branch: str | None = None) -> IssueBrief:
    """
    Print an issue, the open pull requests that mention it, and its comments since the
    branch's last session.

    :param issue: ``#12``, ``12`` or the issue's URL.
    :param branch: The branch whose last session to read since, the checked-out one
        when left out.
    """
    work = issue_work()
    return work.brief(
        work.reference(issue),
        branch or GitCommandRunner(work.checkout.project_root).checked_out_branch(),
    )


@issue_work_app.command(name="claim")
def print_claim(issue: str) -> IssueClaim:
    """
    Assign an issue to the account GitHub is reached as, refusing one someone else has.

    :param issue: ``#12``, ``12`` or the issue's URL.
    """
    work = issue_work()
    return work.claim(work.reference(issue))


@issue_work_app.command(name="list")
def print_selection(
    *,
    author: Annotated[str | None, Parameter(name=IssuePromptsOption.AUTHOR)] = None,
    recent: Annotated[int, Parameter(name=IssuePromptsOption.RECENT)],
) -> IssueSelection:
    """
    Print the newest open issues of the checkout's repository.

    :param author: Whoever opened every listed issue, ``None`` for anyone.
    :param recent: How many of the newest to list.
    """
    return issue_work().selection(RecentIssues(recent, author))


def main() -> int:
    """
    Print the command's report as JSON, or the help the command line asked for.

    :return: The process exit code, per :class:`IssueWorkExitCode`.
    """
    report = issue_work_app(sys.argv[1:], result_action="return_value")
    if report is not None:
        logger.info(json.dumps(report.to_json()))
    return IssueWorkExitCode.SUCCESS


if __name__ == "__main__":
    sys.exit(main())
