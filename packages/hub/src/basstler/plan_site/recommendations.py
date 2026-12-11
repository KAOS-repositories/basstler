"""
What the site publishes of the ranking of what to work on next: the file its pages read
the ranking from, and the page listing it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from krrood.exceptions import DataclassException

from basstler.class_property import classproperty
from basstler.json_model import ValidatedJSONModel
from basstler.plan.work_classification import WorkKind
from basstler.plan_site.cards import (
    PlanItemAction,
    ItemCard,
    ResolveAction,
    ResolveLabel,
)
from basstler.plan_site.locations import SiteTemplate
from basstler.recommender.priority_policy import SizeBucket
from basstler.recommender.work_ranker import RankedTask, RankedWork
from basstler.recommender.work_task import (
    LinkedWork,
    PlanItemTask,
    WaitingWork,
    WorkTask,
)
from basstler.render_common import TemplatePage

# %% where a task is taken up


@dataclass(frozen=True)
class TaskEntryPoint:
    """
    Where the owner takes one task up.
    """

    page_url: str
    """
    The page showing the task's work: its item's card on the site, or its issue.
    """

    action: PlanItemAction | None = None
    """
    What starts or resolves the task's plan item, ``None`` for a task no plan item
    holds.
    """

    @classmethod
    def on_item_card(
        cls, task: PlanItemTask, card: ItemCard, card_url: str
    ) -> TaskEntryPoint:
        """
        :param task: A task on a plan item.
        :param card: The item's card on its plan's page.
        :param card_url: The card's address.
        :return: The card with what it offers; a task moving a pull request on
            resolves the item, whatever status the item records.
        """
        if task.starts_new_work or isinstance(card.action, ResolveAction):
            return cls(card_url, card.action)
        return cls(
            card_url,
            ResolveAction(
                ResolveLabel.RESOLVE,
                task.plan.id,
                task.item.identifier,
                difficulty=task.item.difficulty,
            ),
        )


# %% the published ranking


class RankingFinding(ValidatedJSONModel):
    """
    Something the owner should fix about a task for the policy to rank it well.
    """

    message: str
    """
    What is wrong.
    """

    correction: str
    """
    How to fix it, empty when nothing is suggested.
    """

    @classmethod
    def from_exception(cls, exception: DataclassException) -> RankingFinding:
        """
        :param exception: What the ranking found wrong with a task.
        :return: The finding as published.
        """
        return cls(
            message=exception.error_message(),
            correction=exception.suggest_correction(),
        )


class RecommendedTask(LinkedWork):
    """
    One task of the ranking, as the site publishes it.
    """

    task_source_name: str
    """
    The name the policy's daily queue gives the task source that drew the task.
    """

    kind: WorkKind | None
    """
    What the task's work does to the code, ``None`` when nothing says.
    """

    actionable_because: str
    """
    Why the owner can act on the task now.
    """

    was_reviewed: bool
    """
    Whether a review was already submitted on the task's work.
    """

    leverage: int
    """
    How many committed plan items wait on the task's work.
    """

    size_bucket: SizeBucket | None
    """
    The policy's size bucket holding the task's work, ``None`` while it is not sized.
    """

    points: int
    """
    What the task counts towards the day's point budget.
    """

    action_label: str | None
    """
    What the command does, as the item's card labels it; ``None`` without a command.
    """

    command: str | None
    """
    The command that starts or resolves the task's plan item, ``None`` for a task no
    plan item holds.
    """

    findings: tuple[RankingFinding, ...]
    """
    What the owner should fix about the task for the policy to rank it well.
    """

    @classmethod
    def from_ranked_task(
        cls, ranked: RankedTask, entry_point: TaskEntryPoint
    ) -> RecommendedTask:
        """
        :param ranked: A task as the policy judges it.
        :param entry_point: Where the task is taken up.
        :return: The task as published.
        """
        action = entry_point.action
        return cls(
            repository=ranked.repository,
            title=ranked.title,
            page_url=entry_point.page_url,
            task_source_name=ranked.source_name,
            kind=ranked.kind,
            actionable_because=ranked.actionable_because,
            was_reviewed=ranked.was_reviewed,
            leverage=ranked.leverage,
            size_bucket=ranked.size_bucket,
            points=ranked.points,
            action_label=None if action is None else action.label,
            command=None if action is None else action.command,
            findings=tuple(map(RankingFinding.from_exception, ranked.findings)),
        )


class Recommendations(ValidatedJSONModel):
    """
    The ranking of what to work on next across the hub's repositories, as the site
    publishes it.
    """

    tasks: tuple[RecommendedTask, ...]
    """
    Every task the owner can act on now, first ranked first.
    """

    queue_of_the_day: tuple[RecommendedTask, ...]
    """
    The tasks of the day, in the order of the policy's slots.
    """

    maximum_point_budget_for_the_day: int
    """
    The most points the policy lets the day's tasks add up to.
    """

    slots_without_source: tuple[str, ...]
    """
    Each task source name the policy gives slots that the ranking draws no tasks from.
    """

    waiting: tuple[WaitingWork, ...]
    """
    The work waiting on someone else, which is never ranked.
    """

    @classmethod
    def from_ranked_work(
        cls,
        ranked_work: RankedWork,
        locate_entry_point: Callable[[WorkTask], TaskEntryPoint],
    ) -> Recommendations:
        """
        :param ranked_work: The ranking.
        :param locate_entry_point: Where a ranked task is taken up, given the task.
        :return: The ranking as published.
        """
        queue = ranked_work.queue_of_the_day
        published_tasks, published_queue = (
            tuple(
                RecommendedTask.from_ranked_task(
                    ranked, locate_entry_point(ranked.role_taker)
                )
                for ranked in ranked_tasks
            )
            for ranked_tasks in (ranked_work.tasks, queue.tasks)
        )
        return cls(
            tasks=published_tasks,
            queue_of_the_day=published_queue,
            maximum_point_budget_for_the_day=queue.maximum_point_budget_for_the_day,
            slots_without_source=queue.slots_without_source,
            waiting=ranked_work.waiting,
        )

    @property
    def day_points(self) -> int:
        """
        What the day's tasks add up to.
        """
        return sum(task.points for task in self.queue_of_the_day)

    @property
    def tasks_to_fix(self) -> tuple[RecommendedTask, ...]:
        """
        Each task of :attr:`tasks` that has a finding.
        """
        return tuple(task for task in self.tasks if task.findings)


# %% the page


@dataclass
class RecommendationsPage(TemplatePage):
    """
    The site's page listing the day's queue, every ranked task with its reasons, and the
    work waiting on someone else.
    """

    recommendations: Recommendations
    """
    The ranking the page lists.
    """

    hub_url: str
    """
    The hub's address, linked back up to.
    """

    stylesheet_url: str
    """
    The address of the site's stylesheet.
    """

    @classproperty
    def template(cls) -> str:
        return SiteTemplate.RECOMMENDATIONS.name

    def render(self) -> str:
        """
        :return: The rendered HTML page.
        """
        return self.render_template(
            recommendations=self.recommendations,
            hub_url=self.hub_url,
            stylesheet_url=self.stylesheet_url,
        )
