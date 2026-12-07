"""
The owner's priority policy: every rule the ranking of what to work on next follows,
focus areas included, as one file holds it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import PurePosixPath
from typing import Annotated, Self

import pydantic
import yaml
from pydantic import AfterValidator, ConfigDict, Field

from basstler.github.repository import Repository
from basstler.github.wire_form import RepositoryFullName
from basstler.json_model import ValidatedJSONModel
from basstler.plan.exceptions import UnknownManifestValue
from basstler.plan.model import ManifestKey
from basstler.plan.structure import Item, Plan
from basstler.plan.work_classification import WorkKind
from basstler.recommender.exceptions import (
    EmptyWorkMatcher,
    IncompleteKindOrder,
    RepeatedName,
    SharesOverWhole,
    SizeBucketsOutOfOrder,
    SizePointsNotRising,
    SizeWithoutBucket,
    UndeclaredFocusArea,
)

# %% sections


class PolicySection(ValidatedJSONModel, config=ConfigDict(extra="forbid")):
    """
    A part of the policy file, refusing keys it does not read.
    """


class NamedPolicyEntry(PolicySection, ABC):
    """
    An entry of a policy list whose entries no two share a name.
    """

    @property
    @abstractmethod
    def distinguishing_name(self) -> str:
        """
        The name no other entry of the list shares.
        """

    @staticmethod
    def refuse_repeated_names[Entry: NamedPolicyEntry](
        entries: tuple[Entry, ...],
    ) -> tuple[Entry, ...]:
        """
        :param entries: The list's entries as read.
        :raises RepeatedName: If two entries share a name.
        :return: The same entries.
        """
        names = [entry.distinguishing_name for entry in entries]
        repeated = tuple(sorted({name for name in names if names.count(name) > 1}))
        if repeated:
            raise RepeatedName(repeated)
        return entries


class HasFocusAreaName(PolicySection):
    """
    A policy entry belonging to one focus area.
    """

    focus_area_name: str
    """
    The focus area, by the :attr:`FocusArea.name` the policy declares it under.
    """


# %% focus areas


class FocusArea(NamedPolicyEntry):
    """
    An area of work plans and items serve, such as a degree or a product: why work is
    done.
    """

    name: str
    """
    The name ``plan.yaml``'s ``focus`` gives the area.
    """

    @property
    def distinguishing_name(self) -> str:
        return self.name


# %% the daily queue


class TaskSourceSlotsOfTheDay(NamedPolicyEntry):
    """
    The slots of the daily queue one task source fills.
    """

    task_source_name: str
    """
    The name of the task source that fills the slots.
    """

    slot_count: pydantic.PositiveInt
    """
    How many of the day's tasks the source fills.
    """

    @property
    def distinguishing_name(self) -> str:
        return self.task_source_name


class DailyQueue(PolicySection):
    """
    The shape of one day's queue of tasks and the effort it may hold.
    """

    maximum_point_budget_for_the_day: pydantic.PositiveInt
    """
    The most size-bucket points the day's tasks may add up to.
    """

    slots: Annotated[
        tuple[TaskSourceSlotsOfTheDay, ...],
        Field(min_length=1),
        AfterValidator(NamedPolicyEntry.refuse_repeated_names),
    ]
    """
    The slots, a source an entry, in the order the queue lists them.
    """


# %% effort


class WeeklyTarget(NamedPolicyEntry, HasFocusAreaName):
    """
    The least share of a week's points one focus area takes.
    """

    least_point_share_of_the_week: Annotated[float, Field(gt=0, le=1)]
    """
    The fraction of the week's points spent on the area's items, at least.
    """

    @property
    def distinguishing_name(self) -> str:
        return self.focus_area_name


class SizeBucket(NamedPolicyEntry):
    """
    A size class of a change, like a T-shirt size, and the points a change of that size
    counts for. A change falls in the first bucket whose :attr:`most_changed_lines` its
    added and deleted lines do not exceed; budgets and targets add up these points.
    """

    name: str
    """
    The bucket's label, such as ``S`` or ``XL``.
    """

    points: pydantic.PositiveInt
    """
    What a change in the bucket counts towards a budget or a target.
    """

    most_changed_lines: pydantic.PositiveInt | None = None
    """
    The most added and deleted lines a change in the bucket has, ``None`` for the
    largest bucket, which has no bound.
    """

    @property
    def distinguishing_name(self) -> str:
        return self.name


# %% topics


class WorkMatcher(PolicySection):
    """
    What marks a piece of work, such as a pull request, as about a subject: any one of
    its repositories, path patterns, labels or keywords matching it.
    """

    repositories: tuple[Annotated[Repository, RepositoryFullName()], ...] = ()
    """
    Repositories whose every piece of work matches.
    """

    path_patterns: tuple[str, ...] = ()
    """
    Glob patterns, as git and ``.gitignore`` write them, of the file paths a matching
    change touches.
    """

    labels: tuple[str, ...] = ()
    """
    Issue and pull request labels that mark matching work.
    """

    keywords: tuple[str, ...] = ()
    """
    Words whose presence in a title or description marks matching work.
    """

    @pydantic.model_validator(mode="after")
    def refuse_matching_nothing(self) -> Self:
        """
        :raises EmptyWorkMatcher: If the matcher names nothing it matches.
        :return: The matcher.
        """
        if self.repositories or self.path_patterns or self.labels or self.keywords:
            return self
        raise EmptyWorkMatcher()


class Topic(NamedPolicyEntry, HasFocusAreaName):
    """
    A subject within a focus area, such as a thesis chapter, and what tells that work no
    plan item describes, such as someone else's pull request, is about it. A plan item's
    own ``focus`` names its area without matching.
    """

    name: str
    """
    The topic's name, unique among the policy's topics.
    """

    work_matcher: WorkMatcher
    """
    What marks work as about the topic.
    """

    @property
    def distinguishing_name(self) -> str:
        return self.name


# %% writing


class WritingProject(PolicySection):
    """
    A long document the owner writes, such as a thesis, and the length it aims for.
    """

    repository: Annotated[Repository, RepositoryFullName()]
    """
    The repository holding the document's source.
    """

    target_page_count: pydantic.PositiveInt
    """
    The number of pages the finished document has.
    """

    bibliography_files: tuple[PurePosixPath, ...] = ()
    """
    The document's BibTeX files, relative to the repository's root.
    """


# %% the policy


class PriorityPolicy(PolicySection):
    """
    Every rule the ranking follows, as the owner configures it.
    """

    kind_order: tuple[WorkKind, ...]
    """
    Every item kind once, the kind ranked first leading.
    """

    daily_queue: DailyQueue
    """
    The shape and budget of one day's queue.
    """

    awaiting_review_limit: pydantic.NonNegativeInt
    """
    The most of the owner's own open pull requests that may wait for review while a new
    item starts.
    """

    size_buckets: Annotated[
        tuple[SizeBucket, ...],
        Field(min_length=1),
        AfterValidator(NamedPolicyEntry.refuse_repeated_names),
    ]
    """
    The buckets a change's size falls in, smallest first, each counting more points
    than the one before.
    """

    focus_areas: Annotated[
        tuple[FocusArea, ...], AfterValidator(NamedPolicyEntry.refuse_repeated_names)
    ] = ()
    """
    The areas a plan's or an item's ``focus``, a weekly target and a topic may name.
    """

    weekly_targets: Annotated[
        tuple[WeeklyTarget, ...],
        AfterValidator(NamedPolicyEntry.refuse_repeated_names),
    ] = ()
    """
    The shares of each week's points the focus areas take.
    """

    topics: Annotated[
        tuple[Topic, ...], AfterValidator(NamedPolicyEntry.refuse_repeated_names)
    ] = ()
    """
    The subjects work is grouped by.
    """

    writing_projects: tuple[WritingProject, ...] = ()
    """
    The long documents whose progress the owner tracks.
    """

    @pydantic.field_validator("kind_order")
    @classmethod
    def refuse_incomplete_kind_order(
        cls, kind_order: tuple[WorkKind, ...]
    ) -> tuple[WorkKind, ...]:
        """
        :param kind_order: The kind order as read.
        :raises IncompleteKindOrder: If it does not name every kind exactly once.
        :return: The same order.
        """
        if sorted(kind_order) == sorted(WorkKind):
            return kind_order
        raise IncompleteKindOrder(kind_order)

    @pydantic.field_validator("size_buckets")
    @classmethod
    def refuse_uncovered_sizes(
        cls, size_buckets: tuple[SizeBucket, ...]
    ) -> tuple[SizeBucket, ...]:
        """
        :param size_buckets: The buckets as read.
        :raises SizeWithoutBucket: If the last bucket ends.
        :raises SizeBucketsOutOfOrder: If a bucket does not end above the one before it.
        :return: The same buckets.
        """
        *bounded, largest = size_buckets
        if largest.most_changed_lines is not None:
            raise SizeWithoutBucket(largest.name)
        bounds = tuple(bucket.most_changed_lines for bucket in bounded)
        if None in bounds or list(bounds) != sorted(set(bounds)):
            raise SizeBucketsOutOfOrder(bounds)
        return size_buckets

    @pydantic.field_validator("size_buckets")
    @classmethod
    def refuse_points_not_rising(
        cls, size_buckets: tuple[SizeBucket, ...]
    ) -> tuple[SizeBucket, ...]:
        """
        :param size_buckets: The buckets as read.
        :raises SizePointsNotRising: If a bucket counts no more points than the one
            before it.
        :return: The same buckets.
        """
        points = tuple(bucket.points for bucket in size_buckets)
        if list(points) == sorted(set(points)):
            return size_buckets
        raise SizePointsNotRising(points)

    @pydantic.field_validator("weekly_targets")
    @classmethod
    def refuse_shares_over_whole(
        cls, weekly_targets: tuple[WeeklyTarget, ...]
    ) -> tuple[WeeklyTarget, ...]:
        """
        :param weekly_targets: The targets as read.
        :raises SharesOverWhole: If their shares add up to more than one.
        :return: The same targets.
        """
        total = sum(target.least_point_share_of_the_week for target in weekly_targets)
        if total <= 1:
            return weekly_targets
        raise SharesOverWhole(total)

    @pydantic.model_validator(mode="after")
    def refuse_undeclared_focus_areas(self) -> Self:
        """
        :raises UndeclaredFocusArea: If a weekly target or a topic names an area
            :attr:`focus_areas` does not declare.
        :return: The policy.
        """
        undeclared = tuple(
            dict.fromkeys(
                entry.focus_area_name
                for entry in (*self.weekly_targets, *self.topics)
                if entry.focus_area_name not in self.focus_area_names
            )
        )
        if undeclared:
            raise UndeclaredFocusArea(undeclared, self.focus_area_names)
        return self

    @property
    def focus_area_names(self) -> tuple[str, ...]:
        """
        The name of each of :attr:`focus_areas`, in the file's order.
        """
        return tuple(area.name for area in self.focus_areas)

    @classmethod
    def from_yaml(cls, text: str) -> PriorityPolicy:
        """
        :param text: The policy file's YAML.
        :raises pydantic.ValidationError: If the YAML does not hold a valid policy.
        :return: The policy it holds.
        """
        return cls.from_json(yaml.safe_load(text) or {})

    def undeclared_focus_of(self, plan: Plan) -> tuple[UnknownManifestValue, ...]:
        """
        :param plan: A valid plan.
        :return: Each area the plan's ``focus``, then an item's own, names that
            :attr:`focus_areas` does not declare.
        """
        return (
            *self._undeclared_areas_among(plan.focus, None),
            *(
                undeclared
                for item in plan.items
                if item.focus != plan.focus
                for undeclared in self.undeclared_focus_of_item(item)
            ),
        )

    def undeclared_focus_of_item(self, item: Item) -> tuple[UnknownManifestValue, ...]:
        """
        :param item: An item of a valid plan.
        :return: Each area the item serves that :attr:`focus_areas` does not declare.
        """
        return self._undeclared_areas_among(item.focus, item.identifier)

    def _undeclared_areas_among(
        self, focus: list[str], item_identifier: str | None
    ) -> tuple[UnknownManifestValue, ...]:
        """
        :param focus: The areas a plan or an item serves.
        :param item_identifier: The item serving them, ``None`` for a plan.
        :return: Each of them :attr:`focus_areas` does not declare.
        """
        return tuple(
            UnknownManifestValue(ManifestKey.FOCUS, area_name, item_identifier)
            for area_name in focus
            if area_name not in self.focus_area_names
        )

    def size_bucket_holding(self, changed_line_count: int) -> SizeBucket:
        """
        :param changed_line_count: How many lines a change adds and deletes together.
        :return: The bucket the change falls in.
        """
        return next(
            bucket
            for bucket in self.size_buckets
            if bucket.most_changed_lines is None
            or changed_line_count <= bucket.most_changed_lines
        )

    def size_bucket_named(self, bucket_name: str | None) -> SizeBucket | None:
        """
        :param bucket_name: A size estimate, as a plan item's ``size`` gives it.
        :return: The bucket of that name, ``None`` when :attr:`size_buckets` hold none.
        """
        return next(
            (bucket for bucket in self.size_buckets if bucket.name == bucket_name), None
        )

    def render(self, line_width: int = 92) -> str:
        """
        :param line_width: The column past which long values wrap onto the next line.
        :return: The policy file's YAML.
        """
        return yaml.safe_dump(
            self.to_json(), sort_keys=False, allow_unicode=True, width=line_width
        )
