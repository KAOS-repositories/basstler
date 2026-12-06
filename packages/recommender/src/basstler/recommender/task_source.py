"""
The sources tasks are drawn from: each reads one repository's plans and issues and names
what the owner can do there now, and what waits on someone else.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from functools import cached_property

from basstler.github.issue import AuthoredIssue
from basstler.github.repository import HasRepository
from basstler.github.stack_configuration import (
    CommittedStackConfiguration,
    StackSetting,
)
from basstler.plan.dependencies import DependencyResolver
from basstler.plan.model import ItemStatus
from basstler.plan.structure import Item
from basstler.recommender.dependent_items import DependentItems
from basstler.recommender.work_task import (
    ExternalIssueTask,
    PullRequestStage,
    PullRequestStageTask,
    StartableItemTask,
    WaitingReason,
    WaitingWork,
    WorkTask,
)

# %% what a source reads


@dataclass(frozen=True)
class RepositoryWork(HasRepository):
    """
    What one repository holds to work on: its plans and the issues others opened on it.
    """

    plans: tuple[DependencyResolver, ...]
    """
    Each valid plan of the repository's notes with its dependencies resolved, every item
    holding its live state, its pull request and that pull request's record.
    """

    issues_opened_by_others: tuple[AuthoredIssue, ...] = ()
    """
    The repository's open issues that an account other than the owner's opened.
    """

    @cached_property
    def dependent_items(self) -> DependentItems:
        """
        Which items of :attr:`plans` wait on which.
        """
        return DependentItems.from_plans(self.plans)


# %% the sources


class TaskSource[Task: WorkTask](ABC):
    """
    Draws the tasks of one class from a repository's work.
    """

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

    needs_resolution_label: str = field(
        default_factory=lambda: CommittedStackConfiguration().values()[
            StackSetting.NEEDS_RESOLUTION_LABEL
        ]
    )
    """
    The label marking a pull request that conflicts with its base.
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
            if self._is_open_and_pursued(item)
            and (stage := self._stage_due_on(item)) is not None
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
            if self._is_open_and_pursued(item) and self._stage_due_on(item) is None
        ]

    @staticmethod
    def _is_open_and_pursued(item: Item) -> bool:
        """
        :return: Whether the item has an open pull request and is not set aside.
        """
        return item.has_open_pull_request and item.status is not ItemStatus.DEFERRED

    def _stage_due_on(self, item: Item) -> PullRequestStage | None:
        """
        :return: The stage the item's open pull request needs its owner at, if any.
        """
        return PullRequestStage.due_on(
            item.pull_request_record, self.needs_resolution_label
        )


class ExternalIssueSource(TaskSource[ExternalIssueTask]):
    """
    The open issues others opened: a task for each nobody is assigned to, the assigned
    ones waiting.
    """

    def tasks_in(self, work: RepositoryWork) -> list[ExternalIssueTask]:
        return [
            ExternalIssueTask(work.repository, issue)
            for issue in work.issues_opened_by_others
            if not issue.assignee_logins
        ]

    def waiting_work_in(self, work: RepositoryWork) -> list[WaitingWork]:
        return [
            WaitingWork(work.repository, issue.title, issue.url, WaitingReason.ASSIGNEE)
            for issue in work.issues_opened_by_others
            if issue.assignee_logins
        ]
