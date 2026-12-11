"""
Ranks what the owner can do now across repositories by the priority policy, and fills
the day's queue from the ranking.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from krrood.exceptions import DataclassException
from krrood.patterns.role import Role

from basstler.recommender.exceptions import TaskExceedsPointBudgetOfTheDay
from basstler.recommender.priority_policy import (
    PriorityPolicy,
    SizeBucket,
    TaskSourceSlotsOfTheDay,
)
from basstler.recommender.task_source import (
    IssueSource,
    PullRequestStageSource,
    RepositoryWork,
    StartableItemSource,
    TaskSource,
)
from basstler.recommender.work_task import WaitingWork, WorkTask

# %% a ranked task


@dataclass(frozen=True, order=True)
class RankingCriteria:
    """
    What one task is ranked by, the criterion compared first leading: of two tasks, the
    one whose criteria compare smaller ranks first.
    """

    takes_effort: bool
    """
    Whether the task is more than one click, which ranks it after every task that is
    not.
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

    never_reviewed: bool
    """
    Whether no review was submitted on the task's work yet, which ranks it after work a
    review already went into.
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


@dataclass(eq=False)
class RankedTask(Role[WorkTask]):
    """
    A task as the policy judges it.
    """

    size_bucket: SizeBucket | None
    """
    The policy's bucket holding the task's work, ``None`` when nothing sizes it.
    """

    findings: tuple[DataclassException, ...]
    """
    What the owner should fix about the task for the policy to rank it well.
    """

    @classmethod
    def judged_by(cls, policy: PriorityPolicy, task: WorkTask) -> RankedTask:
        """
        :param policy: The policy to judge by.
        :param task: Something the owner can do now.
        :return: The task with its size bucket and findings, one of them a size above
            the day's whole point budget.
        """
        ranked = cls(
            role_taker=task,
            size_bucket=task.size_bucket_in(policy),
            findings=task.findings_in(policy),
        )
        budget = policy.daily_queue.maximum_point_budget_for_the_day
        if ranked.points > budget:
            ranked.findings += (TaskExceedsPointBudgetOfTheDay(ranked.points, budget),)
        return ranked

    @property
    def points(self) -> int:
        """
        What the task counts towards a budget: its bucket's points, none for a task that
        takes no effort or is not sized.
        """
        if self.role_taker.takes_no_effort or self.size_bucket is None:
            return 0
        return self.size_bucket.points


# %% the day's queue


@dataclass
class QueueOfTheDay:
    """
    The tasks of one day, taken from the highest ranked of each task source the policy
    gives slots.
    """

    maximum_point_budget_for_the_day: int
    """
    The most points the day's tasks add up to, unless one task alone counts more.
    """

    slots_without_source: tuple[str, ...] = ()
    """
    Each task source name the policy gives slots that the ranking draws no tasks from.
    """

    tasks: list[RankedTask] = field(default_factory=list)
    """
    The day's tasks, ordered by the policy's slots and by rank within one source.
    """

    @property
    def day_points(self) -> int:
        """
        What the day's tasks add up to.
        """
        return sum(ranked.points for ranked in self.tasks)

    def has_room_for(self, ranked: RankedTask) -> bool:
        """
        :param ranked: A task not in the queue.
        :return: Whether the task fits the points left; the first task of the day
            always does, so a task above the whole budget takes a day by itself.
        """
        return (
            not self.tasks
            or self.day_points + ranked.points <= self.maximum_point_budget_for_the_day
        )

    def fill(
        self, slot: TaskSourceSlotsOfTheDay, ranked_tasks: Iterable[RankedTask]
    ) -> None:
        """
        Add the highest ranked tasks of one source that fit the day, one per slot.

        :param slot: The source and how many slots of the day it fills.
        :param ranked_tasks: Every task, first ranked first.
        """
        of_source: Iterator[RankedTask] = (
            ranked
            for ranked in ranked_tasks
            if ranked.source_name == slot.task_source_name
        )
        for fitting in of_source:
            if not self.has_room_for(fitting):
                continue
            self.tasks.append(fitting)
            if self.count_of(slot) == slot.slot_count:
                return

    def count_of(self, slot: TaskSourceSlotsOfTheDay) -> int:
        """
        :param slot: A task source's slots of the day.
        :return: How many of the day's tasks that source drew.
        """
        return sum(ranked.source_name == slot.task_source_name for ranked in self.tasks)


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
    Orders tasks by the policy: a task that takes no effort first, then the kind order,
    an open pull request before new work, reviewed work before unreviewed, the higher
    leverage, the smaller size.
    """

    policy: PriorityPolicy
    """
    The rules the ranking follows.
    """

    sources: tuple[TaskSource, ...] = field(
        default_factory=lambda: (
            PullRequestStageSource(),
            StartableItemSource(),
            IssueSource(),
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
                    RankedTask.judged_by(self.policy, task)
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
        return RankedWork(tasks, waiting, self.queue_of_the_day_from(tasks))

    def queue_of_the_day_from(self, tasks: tuple[RankedTask, ...]) -> QueueOfTheDay:
        """
        :param tasks: Every task, first ranked first.
        :return: The day's queue, each slot of the policy filled in the policy's order.
        """
        daily_queue = self.policy.daily_queue
        drawn_names = {source.task_source_name for source in self.sources}
        queue = QueueOfTheDay(
            daily_queue.maximum_point_budget_for_the_day,
            tuple(
                slot.task_source_name
                for slot in daily_queue.slots
                if slot.task_source_name not in drawn_names
            ),
        )
        for slot in daily_queue.slots:
            queue.fill(slot, tasks)
        return queue

    def criteria_of(self, ranked: RankedTask) -> RankingCriteria:
        """
        :param ranked: A task with the size bucket the policy puts it in.
        :return: What the policy ranks it by.
        """
        kind_order = self.policy.kind_order
        size_buckets = self.policy.size_buckets
        return RankingCriteria(
            takes_effort=not ranked.takes_no_effort,
            kind_position=(
                len(kind_order)
                if ranked.kind is None
                else kind_order.index(ranked.kind)
            ),
            starts_new_work=ranked.starts_new_work,
            never_reviewed=not ranked.was_reviewed,
            negated_leverage=-ranked.leverage,
            size_position=(
                len(size_buckets)
                if ranked.size_bucket is None
                else size_buckets.index(ranked.size_bucket)
            ),
        )
