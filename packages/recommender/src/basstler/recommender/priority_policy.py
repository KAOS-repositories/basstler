"""
The owner's priority policy: every rule the ranking of what to work on next follows,
read from one file on the registry's notes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Annotated, Self

import pydantic
import yaml
from pydantic import AfterValidator, ConfigDict, Field
from pydantic_core import PydanticCustomError

from basstler.github.repository import GitHubAddress, Repository
from basstler.github.wire_form import RepositoryFullName
from basstler.json_model import ValidatedJSONModel
from basstler.plan.work_classification import ItemKind
from basstler.plan_site.hub import NotesBranch
from basstler.recommender.locations import RecommenderProjectLocation

# %% violations


class PolicyViolation(StrEnum):
    """
    A rule of the policy its schema alone does not state, as the type of the validation
    error a policy breaking it is refused with.
    """

    INCOMPLETE_KIND_ORDER = "incomplete_kind_order"
    """
    The kind order does not name every item kind exactly once.
    """

    REPEATED_NAME = "repeated_name"
    """
    Two entries of one list share the name the list tells them apart by.
    """

    SHARES_OVER_WHOLE = "shares_over_whole"
    """
    The weekly targets ask for more than all of a week's points.
    """

    SIZE_BUCKETS_OUT_OF_ORDER = "size_buckets_out_of_order"
    """
    A size bucket does not end above the one before it.
    """

    SIZE_WITHOUT_BUCKET = "size_without_bucket"
    """
    The last size bucket ends, so the largest changes fall in none.
    """

    TOPIC_WITHOUT_MATCH = "topic_without_match"
    """
    A topic names no repository, path, label or keyword it matches.
    """

    def refusal(self, message: str, **context: object) -> PydanticCustomError:
        """
        :param message: What is wrong, with ``{key}`` placeholders for *context*.
        :param context: The values the message names.
        :return: The error a policy breaking this rule is refused with.
        """
        return PydanticCustomError(self.value, message, context)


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
        :raises PydanticCustomError: If two entries share a name.
        :return: The same entries.
        """
        names = [entry.distinguishing_name for entry in entries]
        repeated = sorted({name for name in names if names.count(name) > 1})
        if repeated:
            raise PolicyViolation.REPEATED_NAME.refusal(
                "named more than once: {names}", names=", ".join(repeated)
            )
        return entries


# %% the daily queue


class SourceSlots(NamedPolicyEntry):
    """
    The slots of the daily queue one task source fills.
    """

    source: str
    """
    The name of the task source, as the playbook providing it names it.
    """

    slot_count: pydantic.PositiveInt
    """
    How many of the day's tasks the source fills.
    """

    @property
    def distinguishing_name(self) -> str:
        return self.source


class DailyQueue(PolicySection):
    """
    The shape of one day's queue of tasks and the effort it may hold.
    """

    point_budget: pydantic.PositiveInt
    """
    The most size-bucket points the day's tasks may add up to.
    """

    slots: Annotated[
        tuple[SourceSlots, ...],
        Field(min_length=1),
        AfterValidator(NamedPolicyEntry.refuse_repeated_names),
    ]
    """
    The slots, a source an entry, in the order the queue lists them.
    """


# %% effort


class WeeklyTarget(NamedPolicyEntry):
    """
    The least share of a week's points one focus area takes.
    """

    focus: str
    """
    The focus area, by the name ``plan.yaml``'s ``focus`` gives it.
    """

    least_point_share: Annotated[float, Field(gt=0, le=1)]
    """
    The fraction of the week's points spent on the area's items, at least.
    """

    @property
    def distinguishing_name(self) -> str:
        return self.focus


class SizeBucket(NamedPolicyEntry):
    """
    The points a change of up to some number of changed lines is worth.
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


class Topic(NamedPolicyEntry):
    """
    A subject the owner works on, and what a piece of work is about it by.
    """

    name: str
    """
    The topic's name, unique among the policy's topics.
    """

    repositories: tuple[Annotated[Repository, RepositoryFullName()], ...] = ()
    """
    Repositories whose every piece of work is about the topic.
    """

    path_patterns: tuple[str, ...] = ()
    """
    Glob patterns of the file paths a change about the topic touches.
    """

    labels: tuple[str, ...] = ()
    """
    Issue and pull request labels that mark work about the topic.
    """

    keywords: tuple[str, ...] = ()
    """
    Words whose presence in a title or description marks work about the topic.
    """

    @property
    def distinguishing_name(self) -> str:
        return self.name

    @pydantic.model_validator(mode="after")
    def refuse_matching_nothing(self) -> Self:
        """
        :raises PydanticCustomError: If the topic names nothing it matches.
        :return: The topic.
        """
        if self.repositories or self.path_patterns or self.labels or self.keywords:
            return self
        raise PolicyViolation.TOPIC_WITHOUT_MATCH.refusal(
            "topic {name} names no repository, path, label or keyword", name=self.name
        )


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
    The buckets a change's size falls in, smallest first.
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
        :raises PydanticCustomError: If it does not name every kind exactly once.
        :return: The same order.
        """
        if sorted(kind_order) == sorted(ItemKind):
            return kind_order
        raise PolicyViolation.INCOMPLETE_KIND_ORDER.refusal(
            "the kind order names {named} instead of each of {kinds} once",
            named=", ".join(kind_order),
            kinds=", ".join(ItemKind),
        )

    @pydantic.field_validator("size_buckets")
    @classmethod
    def refuse_uncovered_sizes(
        cls, size_buckets: tuple[SizeBucket, ...]
    ) -> tuple[SizeBucket, ...]:
        """
        :param size_buckets: The buckets as read.
        :raises PydanticCustomError: If a bucket does not end above the one before it,
            or the last one ends.
        :return: The same buckets.
        """
        *bounded, largest = size_buckets
        if largest.most_changed_lines is not None:
            raise PolicyViolation.SIZE_WITHOUT_BUCKET.refusal(
                "the last size bucket, {name}, ends; leave its most_changed_lines out",
                name=largest.name,
            )
        bounds = [bucket.most_changed_lines for bucket in bounded]
        if None in bounds or bounds != sorted(set(bounds)):
            raise PolicyViolation.SIZE_BUCKETS_OUT_OF_ORDER.refusal(
                "every size bucket but the last ends above the one before it"
            )
        return size_buckets

    @pydantic.field_validator("weekly_targets")
    @classmethod
    def refuse_shares_over_whole(
        cls, weekly_targets: tuple[WeeklyTarget, ...]
    ) -> tuple[WeeklyTarget, ...]:
        """
        :param weekly_targets: The targets as read.
        :raises PydanticCustomError: If their shares add up to more than one.
        :return: The same targets.
        """
        total = sum(target.least_point_share for target in weekly_targets)
        if total <= 1:
            return weekly_targets
        raise PolicyViolation.SHARES_OVER_WHOLE.refusal(
            "the weekly targets' shares add up to {total}, more than 1", total=total
        )

    @classmethod
    def from_yaml(cls, text: str) -> PriorityPolicy:
        """
        :param text: The policy file's YAML.
        :raises pydantic.ValidationError: If the YAML does not hold a valid policy.
        :return: The policy it holds.
        """
        return cls.from_json(yaml.safe_load(text) or {})

    @classmethod
    def from_registry(
        cls, registry: Repository, remote_root: str = GitHubAddress.WEB
    ) -> PriorityPolicy | None:
        """
        :param registry: The repository whose notes hold the policy.
        :param remote_root: Where repositories are fetched from, as
            :meth:`Repository.clone_url_under` takes it.
        :raises RegistryUnreadableError: If the registry's notes branch cannot be
            fetched.
        :raises pydantic.ValidationError: If the file does not hold a valid policy.
        :return: The policy, or ``None`` when the registry's notes hold none.
        """
        text = NotesBranch.read_registry_file(
            registry, RecommenderProjectLocation.PRIORITY_POLICY, remote_root
        )
        return None if text is None else cls.from_yaml(text)

    def render(self, line_width: int = 92) -> str:
        """
        :param line_width: The column past which long values wrap onto the next line.
        :return: The policy file's YAML.
        """
        return yaml.safe_dump(
            self.to_json(), sort_keys=False, allow_unicode=True, width=line_width
        )
