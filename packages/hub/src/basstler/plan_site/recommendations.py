"""
What the site publishes of the ranking of what to work on next: the file its pages read
the ranking from, and the page listing it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from basstler.class_property import classproperty
from basstler.github.repository import Repository
from basstler.github.wire_form import RepositoryFullName
from basstler.json_model import ValidatedJSONModel
from basstler.plan.work_classification import ItemKind
from basstler.plan_site.cards import ItemAction, ItemCard, ResolveAction, ResolveLabel
from basstler.plan_site.locations import SiteTemplate
from basstler.recommender.priority_policy import DailyQueue
from basstler.recommender.work_ranker import RankedTask, RankedWork
from basstler.recommender.work_task import (
    PlanItemTask,
    TaskSourceName,
    WaitingReason,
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

    action: ItemAction | None = None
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
                task.item.recommended_model,
            ),
        )


# %% the published ranking


class RecommendedTask(ValidatedJSONModel):
    """
    One task of the ranking, as the site publishes it.
    """

    title: str
    """
    What the task's work is.
    """

    repository: Annotated[Repository, RepositoryFullName()]
    """
    The repository whose notes or issues hold the task.
    """

    task_source_name: TaskSourceName
    """
    The task source that drew the task.
    """

    kind: ItemKind | None
    """
    What the task's work does to the code, ``None`` when nothing says.
    """

    reasons: tuple[str, ...]
    """
    Why the task ranks where it does, in the order the ranking compares them.
    """

    size_bucket_name: str | None
    """
    The policy's size bucket holding the task's work, ``None`` while it is not sized.
    """

    points: int
    """
    What the task counts towards the day's point budget.
    """

    page_url: str
    """
    The page showing the task's work.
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

    findings: tuple[str, ...]
    """
    Each value of the task's plan item the policy does not declare, as a sentence.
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
            title=ranked.task.title,
            repository=ranked.task.repository,
            task_source_name=ranked.task.source_name,
            kind=ranked.task.kind,
            reasons=ranked.reasons,
            size_bucket_name=(
                None if ranked.size_bucket is None else ranked.size_bucket.name
            ),
            points=ranked.points,
            page_url=entry_point.page_url,
            action_label=None if action is None else action.label,
            command=None if action is None else action.command,
            findings=tuple(finding.error_message() for finding in ranked.findings),
        )


class WaitingEntry(ValidatedJSONModel):
    """
    One piece of work waiting on someone else, as the site publishes it.
    """

    title: str
    """
    What the work is.
    """

    repository: Annotated[Repository, RepositoryFullName()]
    """
    The repository whose notes or issues hold it.
    """

    page_url: str
    """
    The page of the pull request or issue that waits.
    """

    reason: WaitingReason
    """
    Whom or what it waits on.
    """

    @classmethod
    def from_waiting_work(cls, waiting: WaitingWork) -> WaitingEntry:
        """
        :param waiting: Work the ranking found waiting.
        :return: It as published.
        """
        return cls(
            title=waiting.title,
            repository=waiting.repository,
            page_url=waiting.url,
            reason=waiting.reason,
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

    point_budget_of_the_day: int
    """
    The most points the day's tasks may add up to.
    """

    slots_without_source: tuple[str, ...]
    """
    The task source names the policy gives slots that the ranking has no source for.
    """

    waiting: tuple[WaitingEntry, ...]
    """
    The work waiting on someone else, which is never ranked.
    """

    @classmethod
    def from_ranked_work(
        cls,
        ranked_work: RankedWork,
        daily_queue: DailyQueue,
        locate_entry_point: Callable[[WorkTask], TaskEntryPoint],
    ) -> Recommendations:
        """
        :param ranked_work: The ranking.
        :param daily_queue: The policy's daily queue the ranking filled.
        :param locate_entry_point: Where a ranked task is taken up, given the task.
        :return: The ranking as published.
        """
        queue = ranked_work.queue_of_the_day
        return cls(
            tasks=tuple(
                RecommendedTask.from_ranked_task(
                    ranked, locate_entry_point(ranked.task)
                )
                for ranked in ranked_work.tasks
            ),
            queue_of_the_day=tuple(
                RecommendedTask.from_ranked_task(
                    ranked, locate_entry_point(ranked.task)
                )
                for ranked in queue.tasks
            ),
            point_budget_of_the_day=daily_queue.maximum_point_budget_for_the_day,
            slots_without_source=queue.slots_without_source,
            waiting=tuple(
                WaitingEntry.from_waiting_work(waiting)
                for waiting in ranked_work.waiting
            ),
        )

    @property
    def points_of_the_day(self) -> int:
        """
        What the day's tasks add up to.
        """
        return sum(task.points for task in self.queue_of_the_day)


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
