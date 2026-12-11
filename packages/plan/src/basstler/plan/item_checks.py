"""
The rules every item of a plan follows, one class per rule.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from basstler.plan.exceptions import (
    InvalidBlockers,
    InvalidDependsOn,
    InvalidExternalDependencies,
    InvalidFocus,
    InvalidSources,
    ItemServesSeveralAreas,
    MalformedExperiment,
    MissingDifficulty,
    MissingRequiredKey,
    UnknownManifestValue,
    UnknownRecommendedModel,
    UnknownStatus,
    UnknownTrack,
    ValidationProblem,
    VerdictWithoutExperiment,
)
from basstler.plan.difficulty import ItemDifficulty
from basstler.plan.model import (
    ExternalDependency,
    ItemStatus,
    ManifestKey,
    ReferenceSource,
)
from basstler.plan.model_alias import ModelAlias
from basstler.plan.work_classification import WorkKind

if TYPE_CHECKING:
    from basstler.plan.validation import PlanValidator

# %% item checks


@dataclass(frozen=True)
class ItemCheck(ABC):
    """
    One rule every item of a plan follows; a new rule is a new subclass.
    """

    validator: PlanValidator
    """
    The validation of the plan holding the item.
    """

    @abstractmethod
    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        """
        :param item: The item, as loaded.
        :param item_identifier: The item's effective id.
        :return: Every problem the item has under this rule.
        """


@dataclass(frozen=True)
class TrackCheck(ItemCheck):
    """
    An item's ``track`` names a declared track.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        track = item.get(ManifestKey.TRACK.key)
        if track in self.validator.track_identifiers:
            return []
        return [UnknownTrack(item_identifier, track)]


@dataclass(frozen=True)
class StatusCheck(ItemCheck):
    """
    An item's ``status`` is one :class:`ItemStatus` accepts.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        status = item.get(ManifestKey.STATUS.key)
        if status in ItemStatus.accepted_spellings():
            return []
        return [UnknownStatus(item_identifier, status)]


@dataclass(frozen=True)
class DifficultyCheck(ItemCheck):
    """
    A new item has a ``difficulty`` or the model recorded in its place, and any item's
    ``difficulty`` is an :class:`ItemDifficulty`.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        difficulty = item.get(ManifestKey.DIFFICULTY.key)
        if difficulty in list(ItemDifficulty):
            return []
        if difficulty is not None:
            return [
                UnknownManifestValue(
                    ManifestKey.DIFFICULTY, difficulty, item_identifier
                )
            ]
        if item.get(ManifestKey.RECOMMENDED_MODEL.key) is not None:
            return []
        if self.validator.is_new_item(item_identifier):
            return [MissingDifficulty(item_identifier)]
        return []


@dataclass(frozen=True)
class RecommendedModelCheck(ItemCheck):
    """
    The model an item recorded in place of a difficulty is a :class:`ModelAlias`.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        recommended_model = item.get(ManifestKey.RECOMMENDED_MODEL.key)
        if recommended_model is None or recommended_model in list(ModelAlias):
            return []
        return [UnknownRecommendedModel(item_identifier, recommended_model)]


@dataclass(frozen=True)
class KindCheck(ItemCheck):
    """
    An item's ``kind``, when it has one, is an :class:`WorkKind`.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        kind = item.get(ManifestKey.KIND.key)
        if kind is None or kind in list(WorkKind):
            return []
        return [UnknownManifestValue(ManifestKey.KIND, kind, item_identifier)]


@dataclass(frozen=True)
class ItemFocusCheck(ItemCheck):
    """
    An item's ``focus``, when it has one, is the name of one area.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        focus = item.get(ManifestKey.FOCUS.key)
        if focus is None:
            return []
        if isinstance(focus, list):
            return [ItemServesSeveralAreas(item_identifier, focus)]
        if not isinstance(focus, str):
            return [InvalidFocus(focus, item_identifier)]
        return []


@dataclass(frozen=True)
class SizeCheck(ItemCheck):
    """
    An item's ``size``, when it has one, is the name of one size bucket.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        size = item.get(ManifestKey.SIZE.key)
        if size is None or isinstance(size, str):
            return []
        return [UnknownManifestValue(ManifestKey.SIZE, size, item_identifier)]


@dataclass(frozen=True)
class NewItemRequirementCheck(ItemCheck):
    """
    A new item sets every key the configuration's :class:`NewItemRequirement` names.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        if not self.validator.is_new_item(item_identifier):
            return []
        return [
            MissingRequiredKey(item_identifier, requirement.key)
            for requirement in self.validator.configuration.new_item_requirements
            if item.get(requirement.key.key) is None
        ]


@dataclass(frozen=True)
class DependsOnCheck(ItemCheck):
    """
    An item's ``depends_on`` is a list whose every entry resolves.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        depends_on = item.get(ManifestKey.DEPENDS_ON.key)
        if depends_on is not None and not isinstance(depends_on, list):
            return [InvalidDependsOn(item_identifier, type(depends_on))]
        return [
            problem
            for entry in depends_on or []
            if (problem := self.validator.dependency_problem(item_identifier, entry))
            is not None
        ]


@dataclass(frozen=True)
class ExternalDependenciesCheck(ItemCheck):
    """
    An item's ``external_dependencies`` is a list of readable entries.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        external_dependencies = item.get(ManifestKey.EXTERNAL_DEPENDENCIES.key)
        if external_dependencies is not None and not isinstance(
            external_dependencies, list
        ):
            return [InvalidExternalDependencies(item_identifier, external_dependencies)]
        return [
            InvalidExternalDependencies(item_identifier, entry)
            for entry in external_dependencies or []
            if not ExternalDependency.is_readable(entry)
        ]


@dataclass(frozen=True)
class BlockersCheck(ItemCheck):
    """
    An item's ``blockers`` is a list.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        blockers = item.get(ManifestKey.BLOCKERS.key)
        if blockers is None or isinstance(blockers, list):
            return []
        return [InvalidBlockers(item_identifier, type(blockers))]


@dataclass(frozen=True)
class SourcesCheck(ItemCheck):
    """
    An item's ``sources`` is a list of readable pages.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        sources = item.get(ManifestKey.SOURCES.key)
        if sources is not None and not isinstance(sources, list):
            return [InvalidSources(item_identifier, sources)]
        return [
            InvalidSources(item_identifier, entry)
            for entry in sources or []
            if not ReferenceSource.is_readable(entry)
        ]


@dataclass(frozen=True)
class ExperimentCheck(ItemCheck):
    """
    An item's ``experiment``, when it has one, lists the questions it answers.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        experiment = item.get(ManifestKey.EXPERIMENT.key)
        if experiment is None:
            return []
        problem = MalformedExperiment.from_experiment(experiment, item_identifier)
        return [] if problem is None else [problem]


@dataclass(frozen=True)
class VerdictMarkCheck(ItemCheck):
    """
    An item's ``verdict``, when it has one, is a boolean.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        verdict = item.get(ManifestKey.VERDICT.key)
        if verdict is None or isinstance(verdict, bool):
            return []
        return [UnknownManifestValue(ManifestKey.VERDICT, verdict, item_identifier)]


@dataclass(frozen=True)
class VerdictCheck(ItemCheck):
    """
    A verdict item depends on at least one experiment.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        depends_on = item.get(ManifestKey.DEPENDS_ON.key) or []
        if item.get(ManifestKey.VERDICT.key) is not True or not isinstance(
            depends_on, list
        ):
            return []
        if any(
            self.validator.names_experiment(entry)
            for entry in depends_on
            if isinstance(entry, str)
        ):
            return []
        return [VerdictWithoutExperiment(item_identifier)]
