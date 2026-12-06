"""
Ranks what the owner can do now across repositories by the priority policy, and fills
the day's queue from the ranking.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from basstler.plan.exceptions import UnknownManifestValue
from basstler.recommender.priority_policy import (
    DailyQueue,
    PriorityPolicy,
    SizeBucket,
    TaskSourceSlotsOfTheDay,
)
from basstler.recommender.task_source import (
    ExternalIssueSource,
    PullRequestStageSource,
    RepositoryWork,
    StartableItemSource,
    TaskSource,
)
from basstler.recommender.work_task import TaskSourceName, WaitingWork, WorkTask

# %% a ranked task


@dataclass(frozen=True, order=True)
class RankingCriteria:
    """
    What one task is ranked by, the criterion compared first leading: of two tasks, the
    one whose criteria compare smaller ranks first.
    """

    kind_position: int
    """
    Where the task's kind stands in the policy's kind order, past its end for a task of
    no kind.
    """

    starts_new_work: bool
    """
    Whether the task begins work, which ranks it after moving an open pull request on.
    """

    negated_leverage: int
    """
    The task's leverage negated, so the task more items wait on compares smaller.
    """

    size_position: int
    """
    Where the task's size bucket stands among the policy's, past their end for a task
    nothing sizes.
    """


@dataclass(frozen=True)
class RankedTask:
    """
    One task as the policy judges it.
    """

    task: WorkTask
    """
    What the owner can do.
    """

    size_bucket: SizeBucket | None
    """
    The policy's bucket holding the task's work, ``None`` when nothing sizes it.
    """

    findings: tuple[UnknownManifestValue, ...]
    """
    Each value of the task's plan item the policy does not declare.
    """

    @property
    def points(self) -> int:
        """
        What the task counts towards a budget: its bucket's points, none while it is not
        sized.
        """
        return 0 if self.size_bucket is None else self.size_bucket.points

    @property
    def size_label(self) -> str:
        """
        The task's size as an entry shows it.
        """
        if self.size_bucket is None:
            return "not sized"
        return f"size {self.size_bucket.name}, {self.size_bucket.points} points"

    @property
    def reasons(self) -> tuple[str, ...]:
        """
        Why the task ranks where it does: its kind, why it is actionable, what waits on
        it and its size, in the order they are compared.
        """
        kind = "no kind" if self.task.kind is None else self.task.kind.value
        waiting = (
            ()
            if not self.task.leverage
            else (f"committed items waiting on it: {self.task.leverage}",)
        )
        return (kind, self.task.actionable_because, *waiting, self.size_label)


# %% the day's queue


@dataclass(frozen=True)
class QueueOfTheDay:
    """
    The tasks of one day: the highest ranked of each task source the policy gives slots,
    within the day's point budget.
    """

    tasks: tuple[RankedTask, ...]
    """
    The day's tasks, in the order of the policy's slots and by rank within one source.
    """

    slots_without_source: tuple[str, ...]
    """
    The task source names the policy gives slots that no task source has.
    """

    @property
    def points(self) -> int:
        """
        What the day's tasks add up to.
        """
        return sum(ranked.points for ranked in self.tasks)

    @classmethod
    def filled_from(
        cls, ranked_tasks: tuple[RankedTask, ...], daily_queue: DailyQueue
    ) -> QueueOfTheDay:
        """
        :param ranked_tasks: Every task, first ranked first.
        :param daily_queue: The slots and the point budget of the day.
        :return: The day's queue; a task that would exceed the budget is passed over
            for the next of its source that fits.
        """
        queued: list[RankedTask] = []
        for slot in daily_queue.slots:
            spent = sum(ranked.points for ranked in queued)
            queued.extend(
                cls._tasks_filling(
                    slot,
                    ranked_tasks,
                    daily_queue.maximum_point_budget_for_the_day - spent,
                )
            )
        return cls(
            tuple(queued),
            tuple(
                slot.task_source_name
                for slot in daily_queue.slots
                if slot.task_source_name not in TaskSourceName
            ),
        )

    @staticmethod
    def _tasks_filling(
        slot: TaskSourceSlotsOfTheDay,
        ranked_tasks: tuple[RankedTask, ...],
        point_budget: int,
    ) -> list[RankedTask]:
        """
        :return: The first tasks of the slot's source, as many as it has slots, that fit
            into the budget together.
        """
        chosen: list[RankedTask] = []
        for ranked in ranked_tasks:
            if len(chosen) == slot.slot_count:
                break
            if ranked.task.source_name != slot.task_source_name:
                continue
            if ranked.points > point_budget:
                continue
            chosen.append(ranked)
            point_budget -= ranked.points
        return chosen


# %% the ranking


@dataclass(frozen=True)
class RankedWork:
    """
    What to work on next across repositories, and what waits on someone else.
    """

    tasks: tuple[RankedTask, ...]
    """
    Every task the owner can act on now, first ranked first.
    """

    waiting: tuple[WaitingWork, ...]
    """
    The work that waits on someone else, which is never ranked.
    """

    queue_of_the_day: QueueOfTheDay
    """
    The tasks of :attr:`tasks` the policy's daily queue holds.
    """


@dataclass(frozen=True)
class WorkRanker:
    """
    Orders tasks by the policy's kind order, then moving an open pull request on before
    starting new work, then the higher leverage, then the smaller size bucket.
    """

    policy: PriorityPolicy
    """
    The rules the ranking follows.
    """

    sources: tuple[TaskSource, ...] = field(
        default_factory=lambda: (
            PullRequestStageSource(),
            StartableItemSource(),
            ExternalIssueSource(),
        )
    )
    """
    The sources tasks are drawn from; equally ranked tasks keep the sources' order.
    """

    def rank(self, repositories: Iterable[RepositoryWork]) -> RankedWork:
        """
        :param repositories: Each repository's work; equally ranked tasks keep the
            repositories' order.
        :return: Their tasks ranked, their waiting work and the day's queue.
        """
        repositories = tuple(repositories)
        tasks = tuple(
            sorted(
                (
                    RankedTask(
                        task,
                        task.size_bucket_in(self.policy),
                        task.findings_in(self.policy),
                    )
                    for work in repositories
                    for source in self.sources
                    for task in source.tasks_in(work)
                ),
                key=self.criteria_of,
            )
        )
        waiting = tuple(
            waiting_work
            for work in repositories
            for source in self.sources
            for waiting_work in source.waiting_work_in(work)
        )
        return RankedWork(
            tasks, waiting, QueueOfTheDay.filled_from(tasks, self.policy.daily_queue)
        )

    def criteria_of(self, ranked: RankedTask) -> RankingCriteria:
        """
        :param ranked: A task with the size bucket the policy puts it in.
        :return: What the policy ranks it by.
        """
        kind_order = self.policy.kind_order
        size_buckets = self.policy.size_buckets
        return RankingCriteria(
            kind_position=(
                len(kind_order)
                if ranked.task.kind is None
                else kind_order.index(ranked.task.kind)
            ),
            starts_new_work=ranked.task.starts_new_work,
            negated_leverage=-ranked.task.leverage,
            size_position=(
                len(size_buckets)
                if ranked.size_bucket is None
                else size_buckets.index(ranked.size_bucket)
            ),
        )
