"""
What the owner can do now - start a plan item, move an open pull request on, take an
issue someone else opened - and the work that waits on someone else.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum

from basstler.class_property import classproperty
from basstler.github.issue import AuthoredIssue
from basstler.github.pull_request_state import PullRequestRecord
from basstler.github.repository import HasRepository
from basstler.github.states import CombinedCheckState
from basstler.plan.exceptions import UnknownManifestValue
from basstler.plan.model import ManifestKey
from basstler.plan.structure import Item, Plan
from basstler.plan.work_classification import ItemKind
from basstler.recommender.priority_policy import PriorityPolicy, SizeBucket

# %% what draws a task


class TaskSourceName(StrEnum):
    """
    The task sources a slot of the policy's daily queue may name.
    """

    STARTABLE_ITEM = "startable-item"
    """
    Plan items not started yet whose dependencies are ready to build on.
    """

    PULL_REQUEST_STAGE = "pull-request-stage"
    """
    Open pull requests of plan items that need their owner before anyone else can act.
    """

    EXTERNAL_ISSUE = "external-issue"
    """
    Open issues someone else opened that nobody is assigned to.
    """


# %% an open pull request's stage


class PullRequestStage(StrEnum):
    """
    What an open pull request needs from its owner, the stage due first leading; a
    member's value is what the owner does at it.
    """

    CONFLICTS_WITH_BASE = "resolve its conflicts with its base"
    """
    The pull request cannot merge into its base as it is.
    """

    CHECKS_FAILED = "fix its failing checks"
    """
    A check on the pull request's head failed.
    """

    THREADS_UNRESOLVED = "answer its unresolved review threads"
    """
    A review thread on the pull request is not resolved.
    """

    DRAFT = "review it yourself and mark it ready"
    """
    The pull request is a draft, which it stays until its author has reviewed it.
    """

    @classmethod
    def due_on(
        cls, record: PullRequestRecord, needs_resolution_label: str
    ) -> PullRequestStage | None:
        """
        :param record: An open pull request.
        :param needs_resolution_label: The label marking a pull request that conflicts.
        :return: The stage the pull request needs its owner at, ``None`` while it waits
            on someone else.
        """
        reached = {
            cls.CONFLICTS_WITH_BASE: record.conflicts_with_base(needs_resolution_label),
            cls.CHECKS_FAILED: record.check_state is not None
            and record.check_state.failed,
            cls.THREADS_UNRESOLVED: bool(record.unresolved_review_thread_count),
            cls.DRAFT: record.draft,
        }
        return next((stage for stage in cls if reached[stage]), None)


# %% tasks


@dataclass(frozen=True)
class WorkTask(HasRepository, ABC):
    """
    One thing the owner can do now, in the repository whose notes or issues hold it.
    """

    leverage: int = field(default=0, kw_only=True)
    """
    How many committed plan items wait on the task's work, directly or through other
    items.
    """

    @classproperty
    @abstractmethod
    def source_name(cls) -> TaskSourceName:
        """
        The task source that draws tasks of this class.
        """

    @classproperty
    @abstractmethod
    def starts_new_work(cls) -> bool:
        """
        Whether the task begins work, rather than moving on work a pull request holds.
        """

    @property
    @abstractmethod
    def title(self) -> str:
        """
        What the task's work is, as its plan or its issue titles it.
        """

    @property
    @abstractmethod
    def kind(self) -> ItemKind | None:
        """
        What the task's work does to the code, ``None`` when nothing says.
        """

    @property
    @abstractmethod
    def actionable_because(self) -> str:
        """
        Why the owner can act on the task now.
        """

    @abstractmethod
    def size_bucket_in(self, policy: PriorityPolicy) -> SizeBucket | None:
        """
        :param policy: The policy whose size buckets the task falls in.
        :return: The bucket holding the task's work, ``None`` when nothing sizes it.
        """

    @abstractmethod
    def findings_in(self, policy: PriorityPolicy) -> tuple[UnknownManifestValue, ...]:
        """
        :param policy: The policy the task is ranked by.
        :return: Each value of the task's plan item the policy does not declare.
        """


@dataclass(frozen=True)
class PlanItemTask(WorkTask, ABC):
    """
    A task on one plan item, which holds its live pull request state.
    """

    plan: Plan
    """
    The plan holding the item.
    """

    item: Item
    """
    The item to work on.
    """

    @property
    def title(self) -> str:
        return self.item.title

    @property
    def kind(self) -> ItemKind | None:
        return self.item.kind

    def size_bucket_in(self, policy: PriorityPolicy) -> SizeBucket | None:
        """
        :return: The bucket holding the lines the item's pull request changes; while
            those are unread, the bucket the item's own estimate names.
        """
        record = self.item.pull_request_record
        if record is None or record.changed_line_count is None:
            return policy.size_bucket_named(self.item.size_estimate)
        return policy.size_bucket_holding(record.changed_line_count)

    def findings_in(self, policy: PriorityPolicy) -> tuple[UnknownManifestValue, ...]:
        """
        :return: Each focus area the item serves that the policy does not declare, then
            its size estimate when no bucket of the policy has that name.
        """
        estimate = self.item.size_estimate
        if estimate is None or policy.size_bucket_named(estimate) is not None:
            return policy.undeclared_focus_of_item(self.item)
        return (
            *policy.undeclared_focus_of_item(self.item),
            UnknownManifestValue(ManifestKey.SIZE, estimate, self.item.identifier),
        )


@dataclass(frozen=True)
class StartableItemTask(PlanItemTask):
    """
    Starting a plan item nothing holds back.
    """

    @classproperty
    def source_name(cls) -> TaskSourceName:
        return TaskSourceName.STARTABLE_ITEM

    @classproperty
    def starts_new_work(cls) -> bool:
        return True

    @property
    def actionable_because(self) -> str:
        return "not started, and everything it depends on is ready to build on"


@dataclass(frozen=True)
class PullRequestStageTask(PlanItemTask):
    """
    Moving a plan item's open pull request past the stage it needs its owner at.
    """

    stage: PullRequestStage
    """
    What the pull request needs from its owner.
    """

    @classproperty
    def source_name(cls) -> TaskSourceName:
        return TaskSourceName.PULL_REQUEST_STAGE

    @classproperty
    def starts_new_work(cls) -> bool:
        return False

    @property
    def actionable_because(self) -> str:
        return (
            f"pull request #{self.item.pull_request_number} needs you to "
            f"{self.stage.value}"
        )


@dataclass(frozen=True)
class ExternalIssueTask(WorkTask):
    """
    Taking an open issue someone else opened that nobody is assigned to, ranked as a bug.
    """

    issue: AuthoredIssue
    """
    The issue to take.
    """

    @classproperty
    def source_name(cls) -> TaskSourceName:
        return TaskSourceName.EXTERNAL_ISSUE

    @classproperty
    def starts_new_work(cls) -> bool:
        return True

    @property
    def title(self) -> str:
        return self.issue.title

    @property
    def kind(self) -> ItemKind | None:
        return ItemKind.BUG

    @property
    def actionable_because(self) -> str:
        return (
            f"issue #{self.issue.number}, opened by {self.issue.author_login}, is "
            "assigned to nobody"
        )

    def size_bucket_in(self, policy: PriorityPolicy) -> SizeBucket | None:
        return None

    def findings_in(self, policy: PriorityPolicy) -> tuple[UnknownManifestValue, ...]:
        return ()


# %% waiting work


class WaitingReason(StrEnum):
    """
    Whom or what work that needs nothing from the owner waits on.
    """

    CHECKS_RUNNING = "its checks are still running"
    """
    A pull request whose checks have not all reported yet.
    """

    REVIEW = "waits for a review"
    """
    A pull request out of draft with nothing for its owner to fix.
    """

    ASSIGNEE = "someone is assigned to it"
    """
    An issue someone else opened that an account is assigned to.
    """

    @classmethod
    def of_pull_request(cls, record: PullRequestRecord) -> WaitingReason:
        """
        :param record: An open pull request at no :class:`PullRequestStage`.
        :return: What it waits on.
        """
        if record.check_state in (
            CombinedCheckState.PENDING,
            CombinedCheckState.EXPECTED,
        ):
            return cls.CHECKS_RUNNING
        return cls.REVIEW


@dataclass(frozen=True)
class WaitingWork(HasRepository):
    """
    Work that waits on someone else, which is shown and never queued.
    """

    title: str
    """
    What the work is, as its plan item or its issue titles it.
    """

    url: str
    """
    The page of the pull request or issue that waits.
    """

    reason: WaitingReason
    """
    Whom or what it waits on.
    """
