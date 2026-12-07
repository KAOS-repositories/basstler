"""
The sources tasks are drawn from: each reads one repository's plans and issues and names
what the owner can do there now, and what waits on someone else.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from functools import cached_property

from basstler.class_property import classproperty
from basstler.github.issue import AuthoredIssue
from basstler.github.repository import HasRepository
from basstler.github.repository_resources import TypeBinding
from basstler.github.stack_configuration import (
    CommittedStackConfiguration,
    StackSetting,
)
from basstler.plan.dependencies import DependencyResolver
from basstler.plan.model import ItemStatus
from basstler.plan.structure import Item
from basstler.recommender.dependent_items import DependentItems
from basstler.recommender.work_task import (
    ChecksFailed,
    ConflictsWithBase,
    DraftToReview,
    IssueTask,
    PullRequestStage,
    PullRequestStageTask,
    ReadyToMerge,
    StartableItemTask,
    ThreadsUnresolved,
    WaitingReason,
    WaitingWork,
    WorkTask,
)

# %% what a source reads


@dataclass(frozen=True)
class RepositoryWork(HasRepository):
    """
    What one repository holds to work on: its plans and its open issues.
    """

    plans: tuple[DependencyResolver, ...]
    """
    Each valid plan of the repository's notes with its dependencies resolved, every item
    holding its live state, its pull request and that pull request's record.
    """

    open_issues: tuple[AuthoredIssue, ...] = ()
    """
    The repository's open issues, pull requests left out.
    """

    owner_login: str | None = None
    """
    The login of the account the work is ranked for, ``None`` when it is unknown.
    """

    @cached_property
    def dependent_items(self) -> DependentItems:
        """
        Which items of :attr:`plans` wait on which.
        """
        return DependentItems.from_plans(self.plans)

    @cached_property
    def tracking_issue_numbers(self) -> frozenset[int]:
        """
        The number of each issue a plan of :attr:`plans` is tracked in.
        """
        return frozenset(
            resolver.plan.tracking_issue
            for resolver in self.plans
            if resolver.plan.tracking_issue is not None
        )


# %% the sources


class TaskSource[Task: WorkTask](TypeBinding, ABC):
    """
    Draws the tasks of one class from a repository's work.
    """

    @classproperty
    def task_source_name(cls) -> str:
        """
        The name a slot of the policy's daily queue gives this source.
        """
        return cls.bound_type_argument(TaskSource).source_name

    @abstractmethod
    def tasks_in(self, work: RepositoryWork) -> list[Task]:
        """
        :param work: One repository's work.
        :return: Each task the owner can act on there now.
        """

    @abstractmethod
    def waiting_work_in(self, work: RepositoryWork) -> list[WaitingWork]:
        """
        :param work: One repository's work.
        :return: What this source finds there that waits on someone else.
        """


class StartableItemSource(TaskSource[StartableItemTask]):
    """
    The plan items not started yet, without an open pull request, whose dependencies are
    ready to build on.
    """

    def tasks_in(self, work: RepositoryWork) -> list[StartableItemTask]:
        return [
            StartableItemTask(
                work.repository,
                resolver.plan,
                item,
                leverage=work.dependent_items.count_committed_items_waiting_on(
                    resolver.plan, item
                ),
            )
            for resolver in work.plans
            for item in resolver.plan.items
            if item.status is ItemStatus.NOT_STARTED
            and not item.has_open_pull_request
            and resolver.dependencies_are_ready(item)
        ]

    def waiting_work_in(self, work: RepositoryWork) -> list[WaitingWork]:
        return []


@dataclass(frozen=True)
class PullRequestStageSource(TaskSource[PullRequestStageTask]):
    """
    The open pull requests of plan items not set aside: a task for each at the stage it
    needs its owner at, the others waiting.
    """

    stages: tuple[PullRequestStage, ...] = field(
        default_factory=lambda: (
            ConflictsWithBase(
                CommittedStackConfiguration().values()[
                    StackSetting.NEEDS_RESOLUTION_LABEL
                ]
            ),
            ChecksFailed(),
            ThreadsUnresolved(),
            DraftToReview(),
            ReadyToMerge(),
        )
    )
    """
    The stages a pull request can need its owner at; it is at the first one due.
    """

    def tasks_in(self, work: RepositoryWork) -> list[PullRequestStageTask]:
        return [
            PullRequestStageTask(
                work.repository,
                resolver.plan,
                item,
                stage,
                leverage=work.dependent_items.count_committed_items_waiting_on(
                    resolver.plan, item
                ),
            )
            for resolver in work.plans
            for item in resolver.plan.items
            if (stage := self.stage_due_on(item)) is not None
        ]

    def waiting_work_in(self, work: RepositoryWork) -> list[WaitingWork]:
        return [
            WaitingWork(
                work.repository,
                item.title,
                item.pull_request_reference.url,
                WaitingReason.of_pull_request(item.pull_request_record),
            )
            for resolver in work.plans
            for item in resolver.plan.items
            if self.has_pursued_pull_request(item) and self.stage_due_on(item) is None
        ]

    def has_pursued_pull_request(self, item: Item) -> bool:
        """
        :param item: A plan item holding its live state.
        :return: Whether the item has an open pull request and is not set aside.
        """
        return item.has_open_pull_request and item.status is not ItemStatus.DEFERRED

    def stage_due_on(self, item: Item) -> PullRequestStage | None:
        """
        :param item: A plan item holding its live state.
        :return: The first of :attr:`stages` the item's open pull request is at,
            ``None`` when it is at none or the item has no pursued pull request.
        """
        if not self.has_pursued_pull_request(item):
            return None
        return next(
            (
                stage
                for stage in self.stages
                if stage.is_due_on(item.pull_request_record)
            ),
            None,
        )


class IssueSource(TaskSource[IssueTask]):
    """
    The open issues no plan is tracked in: a task for each that nobody else is assigned
    to, the others waiting.
    """

    def tasks_in(self, work: RepositoryWork) -> list[IssueTask]:
        return [
            IssueTask(work.repository, issue)
            for issue in self.issues_to_take_in(work)
            if not issue.is_assigned_only_to_others(work.owner_login)
        ]

    def waiting_work_in(self, work: RepositoryWork) -> list[WaitingWork]:
        return [
            WaitingWork(work.repository, issue.title, issue.url, WaitingReason.ASSIGNEE)
            for issue in self.issues_to_take_in(work)
            if issue.is_assigned_only_to_others(work.owner_login)
        ]

    def issues_to_take_in(self, work: RepositoryWork) -> list[AuthoredIssue]:
        """
        :param work: One repository's work.
        :return: Its open issues, those its plans are tracked in left out.
        """
        return [
            issue
            for issue in work.open_issues
            if issue.number not in work.tracking_issue_numbers
        ]
