"""
The owner's priority policy: every rule the ranking of what to work on next follows,
read from one file on the registry's notes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import PurePosixPath
from typing import Annotated, Self

import pydantic
import yaml
from pydantic import AfterValidator, ConfigDict, Field

from basstler.github.repository import GitHubAddress, Repository
from basstler.github.wire_form import RepositoryFullName
from basstler.json_model import ValidatedJSONModel
from basstler.plan.validation_configuration import ValidationConfiguration
from basstler.plan.work_classification import ItemKind
from basstler.plan_site.hub import NotesBranch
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
from basstler.recommender.locations import RecommenderProjectLocation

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
    The focus area, by the name ``plan.yaml``'s ``focus`` gives it; the project's
    playbook declares it.
    """


# %% the daily queue


class TaskSourceSlotsOfTheDay(NamedPolicyEntry):
    """
    The slots of the daily queue one task source fills.
    """

    task_source_name: str
    """
    The name of the task source, as the playbook providing it names it.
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

    kind_order: tuple[ItemKind, ...]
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
        cls, kind_order: tuple[ItemKind, ...]
    ) -> tuple[ItemKind, ...]:
        """
        :param kind_order: The kind order as read.
        :raises IncompleteKindOrder: If it does not name every kind exactly once.
        :return: The same order.
        """
        if sorted(kind_order) == sorted(ItemKind):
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

    @classmethod
    def from_yaml(
        cls, text: str, configuration: ValidationConfiguration
    ) -> PriorityPolicy:
        """
        :param text: The policy file's YAML.
        :param configuration: The validation the project's playbook configures.
        :raises pydantic.ValidationError: If the YAML does not hold a valid policy.
        :raises UndeclaredFocusArea: If a weekly target or a topic names an area the
            playbook does not declare.
        :return: The policy it holds.
        """
        policy = cls.from_json(yaml.safe_load(text) or {})
        area_entries = (*policy.weekly_targets, *policy.topics)
        undeclared = tuple(
            dict.fromkeys(
                entry.focus_area_name
                for entry in area_entries
                if not configuration.accepts_focus(entry.focus_area_name)
            )
        )
        if undeclared:
            raise UndeclaredFocusArea(
                undeclared,
                tuple(area.area_name for area in configuration.focus_areas),
            )
        return policy

    @classmethod
    def from_registry(
        cls,
        registry: Repository,
        configuration: ValidationConfiguration,
        remote_root: str = GitHubAddress.WEB,
    ) -> PriorityPolicy | None:
        """
        :param registry: The repository whose notes hold the policy.
        :param configuration: The validation the project's playbook configures.
        :param remote_root: Where repositories are fetched from, as
            :meth:`Repository.clone_url_under` takes it.
        :raises RegistryUnreadableError: If the registry's notes branch cannot be
            fetched.
        :raises pydantic.ValidationError: If the file does not hold a valid policy.
        :raises UndeclaredFocusArea: If a weekly target or a topic names an area the
            playbook does not declare.
        :return: The policy, or ``None`` when the registry's notes hold none.
        """
        text = NotesBranch.read_registry_file(
            registry, RecommenderProjectLocation.PRIORITY_POLICY, remote_root
        )
        return None if text is None else cls.from_yaml(text, configuration)

    def render(self, line_width: int = 92) -> str:
        """
        :param line_width: The column past which long values wrap onto the next line.
        :return: The policy file's YAML.
        """
        return yaml.safe_dump(
            self.to_json(), sort_keys=False, allow_unicode=True, width=line_width
        )
