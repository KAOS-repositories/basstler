"""
The rules every item of a plan follows, one class per rule.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from basstler.plan.decision import Decision
from basstler.plan.exceptions import (
    DependsOnMergedNotDependedOn,
    DependsOnPushesDoneNotDependedOn,
    InvalidBlockers,
    InvalidCommands,
    InvalidDependsOn,
    InvalidExternalDependencies,
    InvalidFocus,
    ItemServesSeveralAreas,
    MissingRecommendedModel,
    InvalidPushesDoneAt,
    MissingRequiredKey,
    UnknownDecision,
    UnknownManifestValue,
    UnknownPerformer,
    UnknownRecommendedModel,
    UnknownStatus,
    UnknownTrack,
    ValidationProblem,
)
from basstler.plan.model import ExternalDependency, ItemStatus, ManifestKey, Performer
from basstler.plan.model_alias import ModelAlias
from basstler.regular_expression import CharacterRange, RegularExpression
from basstler.plan.work_classification import ItemKind

if TYPE_CHECKING:
    from basstler.plan.validation import PlanValidator

COMMIT_IDENTIFIER = RegularExpression.sequence(
    CharacterRange.LOWERCASE_HEXADECIMAL_DIGIT.repeated(40, 40),
    CharacterRange.LOWERCASE_HEXADECIMAL_DIGIT.repeated(24, 24).optional(),
).compiled()
"""
A full git commit id: SHA-1, or SHA-256.
"""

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
class RecommendedModelCheck(ItemCheck):
    """
    A new item a session performs has a ``recommended_model``, and any item's is a
    :class:`ModelAlias`.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        recommended_model = item.get(ManifestKey.RECOMMENDED_MODEL.key)
        if recommended_model is None:
            performed_by = item.get(ManifestKey.PERFORMED_BY.key, Performer.SESSION)
            if performed_by != Performer.OWNER and self.validator.is_new_item(
                item_identifier
            ):
                return [MissingRecommendedModel(item_identifier)]
            return []
        if recommended_model in list(ModelAlias):
            return []
        return [UnknownRecommendedModel(item_identifier, recommended_model)]


@dataclass(frozen=True)
class KindCheck(ItemCheck):
    """
    An item's ``kind``, when it has one, is an :class:`ItemKind`.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        kind = item.get(ManifestKey.KIND.key)
        if kind is None or kind in list(ItemKind):
            return []
        return [UnknownManifestValue(ManifestKey.KIND, kind, item_identifier)]


@dataclass(frozen=True)
class ItemFocusCheck(ItemCheck):
    """
    An item's ``focus``, when it has one, is one area name the configuration accepts.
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
        if self.validator.configuration.accepts_focus(focus):
            return []
        return [UnknownManifestValue(ManifestKey.FOCUS, focus, item_identifier)]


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
class PerformerCheck(ItemCheck):
    """
    An item's ``performed_by``, when it has one, is a :class:`Performer`.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        performed_by = item.get(ManifestKey.PERFORMED_BY.key, Performer.SESSION)
        if performed_by in list(Performer):
            return []
        return [UnknownPerformer(item_identifier, performed_by)]


@dataclass(frozen=True)
class DecisionCheck(ItemCheck):
    """
    An item's ``decision``, when it has one, is a :class:`Decision`.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        decision = item.get(ManifestKey.DECISION.key)
        if decision is None or decision in list(Decision):
            return []
        return [UnknownDecision(item_identifier, decision)]


@dataclass(frozen=True)
class CommandsCheck(ItemCheck):
    """
    An item's ``commands`` and ``done_when`` are each a list of command lines.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        return [
            InvalidCommands(item_identifier, command_key)
            for command_key in (ManifestKey.COMMANDS.key, ManifestKey.DONE_WHEN.key)
            if not isinstance(commands := item.get(command_key) or [], list)
            or not all(isinstance(command, str) for command in commands)
        ]


@dataclass(frozen=True)
class DependsOnMergedCheck(ItemCheck):
    """
    Every entry of an item's ``depends_on_merged`` is also in its ``depends_on``.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        depends_on = item.get(ManifestKey.DEPENDS_ON.key)
        depends_on_merged = item.get(ManifestKey.DEPENDS_ON_MERGED.key) or []
        if isinstance(depends_on_merged, list) and all(
            isinstance(depends_on, list) and entry in depends_on
            for entry in depends_on_merged
        ):
            return []
        return [DependsOnMergedNotDependedOn(item_identifier, depends_on_merged)]


@dataclass(frozen=True)
class DependsOnPushesDoneCheck(ItemCheck):
    """
    Every entry of an item's ``depends_on_pushes_done`` is in its ``depends_on`` and not
    in its ``depends_on_merged``.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        depends_on = item.get(ManifestKey.DEPENDS_ON.key)
        depends_on_merged = item.get(ManifestKey.DEPENDS_ON_MERGED.key) or []
        depends_on_pushes_done = item.get(ManifestKey.DEPENDS_ON_PUSHES_DONE.key) or []
        if isinstance(depends_on_pushes_done, list) and all(
            isinstance(depends_on, list)
            and entry in depends_on
            and entry not in depends_on_merged
            for entry in depends_on_pushes_done
        ):
            return []
        return [
            DependsOnPushesDoneNotDependedOn(item_identifier, depends_on_pushes_done)
        ]


@dataclass(frozen=True)
class PushesDoneAtCheck(ItemCheck):
    """
    An item's ``pushes_done_at``, when it has one, is a full commit id.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        pushes_done_at = item.get(ManifestKey.PUSHES_DONE_AT.key)
        if pushes_done_at is None or (
            isinstance(pushes_done_at, str)
            and COMMIT_IDENTIFIER.fullmatch(pushes_done_at)
        ):
            return []
        return [InvalidPushesDoneAt(item_identifier, pushes_done_at)]
