"""
Decide which skill works on a target - a plan item, an issue or pull request, a
description or a listing of issues - from what the personal-notes branch and GitHub
record about it.
"""

from __future__ import annotations

import json
import sys
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

from cyclopts import App, Parameter

from basstler.class_property import classproperty
from basstler.exit_codes import ExitCode
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubFullClient
from basstler.github.issue import IssueRecord, IssueState, RecentIssues
from basstler.github.issue_reference import IssueReference
from basstler.github.pull_request_source import (
    GitHubPullRequestSource,
    PullRequestSource,
)
from basstler.github.pull_request_state import PullRequestRecord, PullRequestState
from basstler.github.repository import PullRequestReference, Repository
from basstler.github.repository_access import GitHubRepository
from basstler.plan.contribution import (
    IssueKickoffSkill,
    IssuePromptsSkill,
    IssueResolveSkill,
    PlanItemKickoffSkill,
    PlanItemResolveSkill,
    PullRequestKickoffSkill,
    PullRequestResolveSkill,
    WorkOnSkill,
)
from basstler.plan.item_bootstrap.documents import PlanDocuments, ProjectCheckout
from basstler.plan.item_brief import ItemByIdentifier
from basstler.plan.exceptions import TargetBesideIssueListingError
from basstler.plan.item_mode import ExecutionMode, project_root
from basstler.plan.model import ItemStatus, PlanManifest
from basstler.playbook.skill import SessionSkill, SkillInvocation
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

# %% situations


class WorkRoutingExitCode(ExitCode):
    """
    What the routing command's exit status tells the skill that ran it.
    """

    SUCCESS = 0
    """
    A skill was chosen to work on the target.
    """

    USAGE = 2
    """
    The command line was malformed. Exited with by the parser itself.
    """

    NOTHING_TO_RUN = 3
    """
    The target needs no work: it has landed or closed, or does not exist.
    """

    NOT_CHECKED = 4
    """
    What the decision rests on could not be read, so no skill was chosen.
    """


class WorkSituation(StrEnum):
    """
    Where a target's work stands, which alone decides the skill that works on it.
    """

    ITEM_NOT_STARTED = "item-not-started"
    """
    A plan item with no branch and no pull request, recorded as not started.
    """

    ITEM_UNDERWAY = "item-underway"
    """
    A plan item with a branch or a pull request, or recorded as started or held.
    """

    ITEM_LANDED = "item-landed"
    """
    A plan item recorded as done, or whose pull request has merged.
    """

    PULL_REQUEST_OPEN = "pull-request-open"
    """
    An open pull request no plan item tracks.
    """

    PULL_REQUEST_CLOSED = "pull-request-closed"
    """
    A merged or closed pull request no plan item tracks.
    """

    ISSUE_NOT_STARTED = "issue-not-started"
    """
    An open issue no plan item records and no open pull request mentions.
    """

    ISSUE_UNDERWAY = "issue-underway"
    """
    An open issue no plan item records that an open pull request mentions.
    """

    ISSUE_CLOSED = "issue-closed"
    """
    A closed issue no plan item records.
    """

    NO_SUCH_NUMBER = "no-such-number"
    """
    A number the repository has neither an issue nor a pull request of.
    """

    ISSUE_LISTING = "issue-listing"
    """
    A listing of issues to write a prompt for each of.
    """

    NEW_WORK = "new-work"
    """
    A description of work nothing records yet.
    """

    NOT_CHECKED = "not-checked"
    """
    GitHub refused a read the decision rests on.
    """

    @property
    def exit_code(self) -> WorkRoutingExitCode:
        """
        The status the routing command exits with in this situation.
        """
        if self is WorkSituation.NOT_CHECKED:
            return WorkRoutingExitCode.NOT_CHECKED
        if self in {
            WorkSituation.ITEM_LANDED,
            WorkSituation.PULL_REQUEST_CLOSED,
            WorkSituation.ISSUE_CLOSED,
            WorkSituation.NO_SUCH_NUMBER,
        }:
            return WorkRoutingExitCode.NOTHING_TO_RUN
        return WorkRoutingExitCode.SUCCESS


# %% the skill run


@dataclass(frozen=True)
class RunOptions:
    """
    How the user asked the routed skill to run, whichever skill it is.
    """

    mode: ExecutionMode | None = None
    """
    The execution mode the user named, ``None`` to leave it to the settings.
    """

    in_worktree: bool = False
    """
    Whether the run works in a git worktree of its own.
    """


@dataclass(frozen=True)
class RoutedInvocation(SkillInvocation, ABC):
    """
    A run of the skill a target is routed to.
    """

    options: RunOptions = field(default_factory=RunOptions, kw_only=True)
    """
    How the user asked it to run.
    """

    @property
    @abstractmethod
    def target_arguments(self) -> tuple[str, ...]:
        """
        The arguments naming what the skill works on.
        """

    @property
    def arguments(self) -> tuple[str, ...]:
        mode = (self.options.mode.value,) if self.options.mode else ()
        return (*self.target_arguments, *mode)


@dataclass(frozen=True)
class PlanItemInvocation(RoutedInvocation, ABC):
    """
    A run of a skill that works on one plan item.
    """

    plan_identifier: str
    """
    The item's plan.
    """

    item_identifier: str
    """
    The item's id.
    """

    @property
    def target_arguments(self) -> tuple[str, ...]:
        return (self.plan_identifier, self.item_identifier)


@dataclass(frozen=True)
class PlanItemKickoffInvocation(PlanItemInvocation):
    """
    Starting a plan item.
    """

    @classproperty
    def skill(cls) -> type[SessionSkill]:
        return PlanItemKickoffSkill


@dataclass(frozen=True)
class PlanItemResolveInvocation(PlanItemInvocation):
    """
    Resolving or resuming a plan item.
    """

    @classproperty
    def skill(cls) -> type[SessionSkill]:
        return PlanItemResolveSkill


@dataclass(frozen=True)
class PullRequestResolveInvocation(RoutedInvocation):
    """
    Resolving or resuming a pull request no plan item tracks.
    """

    number: int
    """
    The pull request's number in the checkout's repository.
    """

    @classproperty
    def skill(cls) -> type[SessionSkill]:
        return PullRequestResolveSkill

    @property
    def target_arguments(self) -> tuple[str, ...]:
        return (str(self.number),)


@dataclass(frozen=True)
class PullRequestKickoffInvocation(RoutedInvocation):
    """
    Starting work nothing records yet.
    """

    description: str
    """
    The work, as the user described it.
    """

    @classproperty
    def skill(cls) -> type[SessionSkill]:
        return PullRequestKickoffSkill

    @property
    def target_arguments(self) -> tuple[str, ...]:
        return (self.description,)


@dataclass(frozen=True)
class IssueInvocation(RoutedInvocation, ABC):
    """
    A run of a skill that works on one issue no plan item records.
    """

    issue: IssueReference
    """
    The issue.
    """

    @property
    def target_arguments(self) -> tuple[str, ...]:
        return (self.issue.url,)


@dataclass(frozen=True)
class IssueKickoffInvocation(IssueInvocation):
    """
    Starting an issue no open pull request mentions.
    """

    @classproperty
    def skill(cls) -> type[SessionSkill]:
        return IssueKickoffSkill


@dataclass(frozen=True)
class IssueResolveInvocation(IssueInvocation):
    """
    Resuming an issue an open pull request mentions.
    """

    @classproperty
    def skill(cls) -> type[SessionSkill]:
        return IssueResolveSkill


class IssuePromptsOption(StrEnum):
    """
    The options the issue-prompts skill takes, naming its listing's filters.
    """

    AUTHOR = "--author"
    """
    Whoever opened every listed issue.
    """

    RECENT = "--recent"
    """
    How many of the newest issues to list.
    """


@dataclass(frozen=True)
class IssuePromptsInvocation(RoutedInvocation):
    """
    Writing one prompt per listed issue.
    """

    recent: RecentIssues
    """
    The issues to write prompts for.
    """

    prompts_in_worktree: bool = False
    """
    Whether each prompt asks for a git worktree of its own.
    """

    @classproperty
    def skill(cls) -> type[SessionSkill]:
        return IssuePromptsSkill

    @property
    def target_arguments(self) -> tuple[str, ...]:
        filters = (
            (IssuePromptsOption.AUTHOR, self.recent.author),
            (IssuePromptsOption.RECENT, self.recent.count),
        )
        worktree = (
            (WorkRoutingOption.WORKTREE.value,) if self.prompts_in_worktree else ()
        )
        return (
            *(
                word
                for option, value in filters
                if value is not None
                for word in (option.value, str(value))
            ),
            *worktree,
        )


@dataclass(frozen=True)
class WorkOnInvocation(SkillInvocation):
    """
    Working on a plan item through the skill that routes it.
    """

    plan_identifier: str
    """
    The item's plan.
    """

    item_identifier: str
    """
    The item's id.
    """

    @classproperty
    def skill(cls) -> type[SessionSkill]:
        return WorkOnSkill

    @property
    def arguments(self) -> tuple[str, ...]:
        return (self.plan_identifier, self.item_identifier)


# %% what the records say


@dataclass(frozen=True)
class PlanItemRecord:
    """
    One plan item as its manifest records it.
    """

    plan_identifier: str
    """
    The item's plan.
    """

    item_identifier: str
    """
    The item's id.
    """

    status: ItemStatus
    """
    The status the manifest records.
    """

    branch: str | None
    """
    The branch the item is developed on, ``None`` before it has one.
    """

    pull_request: PullRequestReference | None
    """
    The item's pull request, ``None`` before it has one.
    """

    @property
    def is_untouched(self) -> bool:
        """
        Whether nothing has started the item: no branch, no pull request, not started.
        """
        return (
            self.status is ItemStatus.NOT_STARTED
            and self.branch is None
            and self.pull_request is None
        )

    def to_json(self) -> dict[str, Any]:
        """
        :return: The record as the routing report shows it.
        """
        return {
            "plan": self.plan_identifier,
            "item": self.item_identifier,
            "status": self.status.value,
            "branch": self.branch,
            "pull_request": self.pull_request.number if self.pull_request else None,
        }


@dataclass(frozen=True)
class PullRequestFacts:
    """
    A pull request's live state, as far as routing reads it.
    """

    reference: PullRequestReference
    """
    The pull request.
    """

    state: PullRequestState | None
    """
    Whether it is open or closed, ``None`` when the repository has no such pull request.
    """

    merged: bool
    """
    Whether its changes landed.
    """

    @classmethod
    def from_record(
        cls, reference: PullRequestReference, record: PullRequestRecord | None
    ) -> PullRequestFacts:
        """
        :param reference: The pull request.
        :param record: Its live state, ``None`` when the repository has no such pull
            request.
        :return: What routing reads of it.
        """
        if record is None:
            return cls(reference, None, False)
        return cls(reference, record.state, record.was_merged)

    def to_json(self) -> dict[str, Any]:
        """
        :return: The facts as the routing report shows them.
        """
        return {
            "repository": self.reference.repository.full_name,
            "number": self.reference.number,
            "state": self.state.value if self.state else None,
            "merged": self.merged,
        }


@dataclass(frozen=True)
class IssueFacts:
    """
    An issue's live state, as far as routing reads it.
    """

    reference: IssueReference
    """
    The issue.
    """

    state: IssueState | None
    """
    Whether it is open or closed, ``None`` when the repository has no such issue.
    """

    mentioning_pull_requests: tuple[IssueReference, ...] = ()
    """
    The open pull requests that mention it, read only while it is open.
    """

    def to_json(self) -> dict[str, Any]:
        """
        :return: The facts as the routing report shows them.
        """
        return {
            "repository": self.reference.repository.full_name,
            "number": self.reference.number,
            "state": self.state.value if self.state else None,
            "mentioning_pull_requests": [
                mention.pull_request.url for mention in self.mentioning_pull_requests
            ],
        }


@dataclass(frozen=True)
class WorkRecords:
    """
    Where routing reads what is recorded about work: the checkout's personal-notes branch
    and GitHub.
    """

    project_root: Path
    """
    The checkout whose notes branch holds the plans.
    """

    pull_request_source: PullRequestSource
    """
    Where pull requests' live state is read from.
    """

    client: GitHubFullClient
    """
    Where issues' live state is read from.
    """

    @property
    def repository(self) -> Repository:
        """
        The repository the checkout's ``origin`` names.
        """
        return Repository.from_configured_remote(GitCommandRunner(self.project_root))

    def plan_item(self, plan_identifier: str, item_identifier: str) -> PlanItemRecord:
        """
        :param plan_identifier: The plan's id.
        :param item_identifier: The item's id.
        :raises UnknownPlanError: If the notes branch has no such plan.
        :raises ItemNotTrackedError: If the plan has no such item.
        :return: The item as the freshly fetched notes branch records it.
        """
        manifest = PlanManifest(
            PlanDocuments.load(plan_identifier, self.project_root).manifest
        )
        item = ItemByIdentifier(item_identifier).select(manifest)
        return PlanItemRecord(
            plan_identifier=plan_identifier,
            item_identifier=item.identifier,
            status=item.status,
            branch=item.branch,
            pull_request=(
                PullRequestReference(
                    manifest.repository_of(item), item.pull_request_number
                )
                if item.pull_request_number is not None
                else None
            ),
        )

    def item_recording(self, reference: IssueReference) -> PlanItemRecord | None:
        """
        :param reference: A number of a repository's issues and pull requests.
        :return: The plan item that records it as its pull request or as the issue
            briefing it, ``None`` when no plan does.
        """
        checkout = ProjectCheckout(self.project_root)
        checkout.fetch_notes_branch()
        with tempfile.TemporaryDirectory() as scratch:
            plans = checkout.check_out_manifests(Path(scratch))
            tracking = plans.references_by_pull_request.get(
                reference.pull_request
            ) or plans.references_by_issue.get(reference)
        if tracking is None:
            return None
        return self.plan_item(tracking.plan_id, tracking.item_identifier)

    def pull_request(self, reference: PullRequestReference) -> PullRequestFacts | None:
        """
        :param reference: A pull request.
        :return: Its live state, ``None`` when GitHub refuses to read its repository.
        """
        if self.pull_request_source.read_failure_of(reference.repository) is not None:
            return None
        return PullRequestFacts.from_record(
            reference, self.pull_request_source.pull_request(reference)
        )

    def issue(self, reference: IssueReference) -> IssueFacts:
        """
        :param reference: A number its repository has no pull request of.
        :raises GitHubRequestFailed: If GitHub refuses the read for a reason other than
            there being no such issue.
        :return: The issue's live state.
        """
        answer = self.client.attempt_get(
            f"/{reference.repository.issue_path(reference.number)}"
        )
        if answer.is_not_found:
            return IssueFacts(reference, None)
        issue = IssueRecord.from_json(answer.raise_if_failed())
        if issue.state is IssueState.CLOSED:
            return IssueFacts(reference, issue.state)
        mentions = GitHubRepository(
            reference.repository, self.client
        ).pull_requests_mentioning(reference.number)
        return IssueFacts(reference, issue.state, tuple(mentions))


# %% the decision


@dataclass(frozen=True)
class WorkRoute:
    """
    The skill a target is routed to, the situation that decided it, and what was read.
    """

    situation: WorkSituation
    """
    Where the target's work stands.
    """

    invocation: RoutedInvocation | None = None
    """
    The skill run that works on it, ``None`` when there is nothing to run.
    """

    item: PlanItemRecord | None = None
    """
    The plan item the decision read, if any.
    """

    pull_request: PullRequestFacts | None = None
    """
    The pull request the decision read, if any.
    """

    issue: IssueFacts | None = None
    """
    The issue the decision read, if any.
    """

    unreadable_repository: Repository | None = None
    """
    The repository GitHub refused to read, when that left the decision not checked.
    """

    def to_json(self) -> dict[str, Any]:
        """
        :return: The decision as the routing command prints it.
        """
        invocation = self.invocation
        return {
            "situation": self.situation.value,
            "skill": invocation.skill.skill_name if invocation else None,
            "arguments": invocation.argument_text if invocation else None,
            "command": invocation.command_line if invocation else None,
            "in_worktree": invocation.options.in_worktree if invocation else False,
            "item": self.item.to_json() if self.item else None,
            "pull_request": self.pull_request.to_json() if self.pull_request else None,
            "issue": self.issue.to_json() if self.issue else None,
            "unreadable_repository": (
                self.unreadable_repository.full_name
                if self.unreadable_repository
                else None
            ),
        }


# %% targets


class WorkTarget(ABC):
    """
    What the user asked to work on.
    """

    @abstractmethod
    def route(self, records: WorkRecords, options: RunOptions) -> WorkRoute:
        """
        :param records: Where the target's state is read from.
        :param options: How the user asked the chosen skill to run.
        :return: The skill that works on the target, from its state alone.
        """

    @staticmethod
    def from_words(words: tuple[str, ...], repository: Repository) -> WorkTarget:
        """
        :param words: The target as the user wrote it, a description as one word.
        :param repository: The repository a bare number belongs to.
        :return: A plan item for two words, an issue or pull request for one naming a
            number, else a description.
        """
        if len(words) == 2:
            return PlanItemTarget(*words)
        reference = IssueReference.from_text(words[0], repository) if words else None
        if len(words) == 1 and reference is not None:
            return NumberedTarget(reference)
        return DescriptionTarget(" ".join(words))


@dataclass(frozen=True)
class PlanItemTarget(WorkTarget):
    """
    A plan item, named by its plan and its id.
    """

    plan_identifier: str
    """
    The item's plan.
    """

    item_identifier: str
    """
    The item's id.
    """

    def route(self, records: WorkRecords, options: RunOptions) -> WorkRoute:
        item = records.plan_item(self.plan_identifier, self.item_identifier)
        if item.status is ItemStatus.DONE:
            return WorkRoute(WorkSituation.ITEM_LANDED, item=item)
        pull_request = (
            records.pull_request(item.pull_request) if item.pull_request else None
        )
        if item.pull_request is not None and pull_request is None:
            return WorkRoute(
                WorkSituation.NOT_CHECKED,
                item=item,
                unreadable_repository=item.pull_request.repository,
            )
        if pull_request and pull_request.merged:
            return WorkRoute(
                WorkSituation.ITEM_LANDED, item=item, pull_request=pull_request
            )
        if item.is_untouched:
            return WorkRoute(
                WorkSituation.ITEM_NOT_STARTED,
                PlanItemKickoffInvocation(
                    item.plan_identifier, item.item_identifier, options=options
                ),
                item=item,
            )
        return WorkRoute(
            WorkSituation.ITEM_UNDERWAY,
            PlanItemResolveInvocation(
                item.plan_identifier, item.item_identifier, options=options
            ),
            item=item,
            pull_request=pull_request,
        )


@dataclass(frozen=True)
class NumberedTarget(WorkTarget):
    """
    A number of a repository's issues and pull requests, routed as the plan item that
    records it, else as its pull request, else as its issue.
    """

    reference: IssueReference
    """
    The issue or pull request.
    """

    def route(self, records: WorkRecords, options: RunOptions) -> WorkRoute:
        item = records.item_recording(self.reference)
        if item is not None:
            return PlanItemTarget(item.plan_identifier, item.item_identifier).route(
                records, options
            )
        pull_request = records.pull_request(self.reference.pull_request)
        if pull_request is None:
            return WorkRoute(
                WorkSituation.NOT_CHECKED,
                unreadable_repository=self.reference.repository,
            )
        if pull_request.state is None:
            return self.issue_route(records.issue(self.reference), options)
        if pull_request.merged or pull_request.state is PullRequestState.CLOSED:
            return WorkRoute(
                WorkSituation.PULL_REQUEST_CLOSED, pull_request=pull_request
            )
        return WorkRoute(
            WorkSituation.PULL_REQUEST_OPEN,
            PullRequestResolveInvocation(self.reference.number, options=options),
            pull_request=pull_request,
        )

    @staticmethod
    def issue_route(issue: IssueFacts, options: RunOptions) -> WorkRoute:
        """
        :param issue: An issue no plan item records, of a number no pull request has.
        :param options: How the user asked the chosen skill to run.
        :return: The skill that works on it, from its state alone.
        """
        if issue.state is None:
            return WorkRoute(WorkSituation.NO_SUCH_NUMBER, issue=issue)
        if issue.state is IssueState.CLOSED:
            return WorkRoute(WorkSituation.ISSUE_CLOSED, issue=issue)
        if issue.mentioning_pull_requests:
            return WorkRoute(
                WorkSituation.ISSUE_UNDERWAY,
                IssueResolveInvocation(issue.reference, options=options),
                issue=issue,
            )
        return WorkRoute(
            WorkSituation.ISSUE_NOT_STARTED,
            IssueKickoffInvocation(issue.reference, options=options),
            issue=issue,
        )


@dataclass(frozen=True)
class DescriptionTarget(WorkTarget):
    """
    Work described in words, which nothing records yet.
    """

    description: str
    """
    The description.
    """

    def route(self, records: WorkRecords, options: RunOptions) -> WorkRoute:
        return WorkRoute(
            WorkSituation.NEW_WORK,
            PullRequestKickoffInvocation(self.description, options=options),
        )


@dataclass(frozen=True)
class IssueListingTarget(WorkTarget):
    """
    A listing of issues, each to be worked on by a prompt of its own.
    """

    recent: RecentIssues
    """
    The issues listed.
    """

    prompts_in_worktree: bool = False
    """
    Whether each issue's prompt asks for a git worktree of its own.
    """

    def route(self, records: WorkRecords, options: RunOptions) -> WorkRoute:
        return WorkRoute(
            WorkSituation.ISSUE_LISTING,
            IssuePromptsInvocation(
                self.recent, self.prompts_in_worktree, options=options
            ),
        )


# %% the command line


@dataclass(frozen=True)
class WorkRequest:
    """
    A target and how the user asked its skill to run, as the command line gives them.
    """

    target: WorkTarget
    """
    What to work on.
    """

    options: RunOptions
    """
    How the user asked the routed skill to run.
    """

    @classmethod
    def from_words(
        cls, words: tuple[str, ...], in_worktree: bool, repository: Repository
    ) -> WorkRequest:
        """
        :param words: The target as the user wrote it, optionally followed by a mode.
        :param in_worktree: Whether the user asked for a worktree of its own.
        :param repository: The repository a bare number belongs to.
        :return: The request, its last word read as a mode when it names one and
            follows a target.
        """
        mode = (
            ExecutionMode(words[-1])
            if len(words) > 1 and words[-1] in ExecutionMode
            else None
        )
        target_words = words[:-1] if mode else words
        return cls(
            WorkTarget.from_words(target_words, repository),
            RunOptions(mode, in_worktree),
        )


class WorkRoutingOption(StrEnum):
    """
    The options the routing command accepts.
    """

    WORKTREE = "--worktree"
    """
    Run the routed skill in a git worktree of its own.
    """

    ISSUES = "--issues"
    """
    List issues to write a prompt for each, instead of naming a target.
    """


work_routing_app = App(
    name="basstler.plan.work_routing",
    help=(
        "Decide which skill works on a plan item, an issue or pull request, a"
        " description or a listing of issues."
    ),
)
"""
This module's command line.
"""


@work_routing_app.default
def route(
    *words: str,
    in_worktree: Annotated[
        bool, Parameter(name=WorkRoutingOption.WORKTREE, negative=())
    ] = False,
    lists_issues: Annotated[
        bool, Parameter(name=WorkRoutingOption.ISSUES, negative=())
    ] = False,
    author: Annotated[str | None, Parameter(name=IssuePromptsOption.AUTHOR)] = None,
    recent: Annotated[int, Parameter(name=IssuePromptsOption.RECENT)] = 10,
) -> WorkRoute:
    """
    Decide the skill that works on a target.

    :param words: A plan id and an item id, an issue's or pull request's number or
        URL, or a description as one argument; then optionally ``plan``, ``auto`` or
        ``ask``. None with ``--issues``.
    :param in_worktree: Whether the routed skill runs in a worktree of its own.
    :param lists_issues: Whether to list issues instead of naming a target.
    :param author: Whoever opened every listed issue, ``None`` for anyone.
    :param recent: How many of the newest open issues to list.
    :raises TargetBesideIssueListingError: If words name a target beside ``--issues``.
    """
    if lists_issues and words:
        raise TargetBesideIssueListingError(words)
    source = GitHubPullRequestSource.from_environment(
        reads_check_states=False, reads_upstream_pull_requests=False
    )
    records = WorkRecords(project_root(), source, source.client)
    if lists_issues:
        return IssueListingTarget(RecentIssues(recent, author), in_worktree).route(
            records, RunOptions()
        )
    request = WorkRequest.from_words(words, in_worktree, records.repository)
    return request.target.route(records, request.options)


def main() -> int:
    """
    Print the routing decision as JSON, or the help the command line asked for.

    :return: The process exit code, per :class:`WorkRoutingExitCode`.
    """
    decision = work_routing_app(sys.argv[1:], result_action="return_value")
    if decision is None:
        return WorkRoutingExitCode.SUCCESS
    logger.info(json.dumps(decision.to_json()))
    return int(decision.situation.exit_code)


if __name__ == "__main__":
    sys.exit(main())
