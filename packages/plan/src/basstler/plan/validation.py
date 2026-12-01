"""
Checks a freshly loaded plan.yaml against the schema rules in plan-schema.md, reporting
every :class:`~basstler.plan.exceptions.ValidationProblem` it carries at once.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

import rustworkx

from basstler.github.repository import Repository
from basstler.plan.dependencies import (
    DependencyReference,
    PlanDirectory,
    ResolvedDependency,
)
from basstler.plan.exceptions import (
    DependencyCycle,
    DuplicateItemId,
    InvalidBlockers,
    InvalidDependsOn,
    InvalidExternalDependencies,
    InvalidFocus,
    InvalidLandedItemCount,
    InvalidManifestRoot,
    InvalidSchemaVersion,
    MalformedDependencyReference,
    MissingRequiredKey,
    MissingPlanDirectory,
    MissingRecommendedModel,
    PlanInAnotherRepository,
    PlanValidationError,
    RemovedItemStillNamed,
    SelfPlanReference,
    SharedBranch,
    UnknownDependency,
    UnknownDependencyPlan,
    UnknownManifestValue,
    UnknownRecommendedModel,
    UnknownStatus,
    UnknownTrack,
    UnknownWave,
    ValidationProblem,
)
from basstler.plan.model import ExternalDependency, ItemStatus, ManifestKey
from basstler.plan.model_alias import ModelAlias
from basstler.plan.work_classification import (
    FocusArea,
    ItemKind,
    NewItemRequirement,
)
from basstler.playbook.playbook import Playbook, PlaybookFile

# %% playbook configuration


@dataclass(frozen=True)
class ValidationConfiguration:
    """
    What a playbook configures about a plan's validation.
    """

    focus_areas: tuple[FocusArea, ...] = ()
    """
    The areas a ``focus`` may name; while there are none, a ``focus`` may name any.
    """

    new_item_requirements: tuple[NewItemRequirement, ...] = field(
        default_factory=lambda: NewItemRequirement.defaults
    )
    """
    The keys a new item must set.
    """

    def accepts_focus(self, spelling: Any) -> bool:
        """
        :param spelling: One entry of a ``focus``.
        :return: Whether it names one of :attr:`focus_areas`, or none are declared.
        """
        return not self.focus_areas or spelling in {
            area.spelling for area in self.focus_areas
        }

    @classmethod
    def from_playbook(cls, playbook: Playbook) -> ValidationConfiguration:
        """
        :param playbook: The playbook a project runs basstler with.
        :return: The configuration its components give.
        """
        return cls(
            playbook.components_of(FocusArea),
            playbook.components_of(NewItemRequirement),
        )

    @classmethod
    def from_project(cls, project_root: Path) -> ValidationConfiguration:
        """
        :param project_root: The root of a project.
        :return: The configuration of the playbook the project declares, or the
            default one when it declares none, which loads no distribution.
        """
        playbook_file = PlaybookFile(project_root)
        if not playbook_file.path.is_file():
            return cls()
        return cls.from_playbook(playbook_file.read())


# %% dependency cycles


@dataclass
class DependencyGraph:
    """
    The ``depends_on`` graph reachable from one plan's own items.

    Each node holds its key, written the way a manifest names it: a bare id for an item
    of that plan, ``<plan-id>/<item-id>`` for an item of another plan. Only what the
    plan can reach is walked, so a cycle wholly inside some other plan is that plan's
    own to report.
    """

    plan_id: Any
    """
    The validated plan's own id.
    """

    plan_directory: PlanDirectory | None = None
    """
    The plans a cross-plan reference resolves against.
    """

    graph: rustworkx.PyDiGraph = field(default_factory=rustworkx.PyDiGraph)
    """
    Every node reached so far, with an edge from each node to every entry it depends on.
    """

    node_indices_by_key: dict[str, int] = field(default_factory=dict)
    """
    Each node's index in :attr:`graph`, by its key.
    """

    walked_keys: set[str] = field(default_factory=set)
    """
    The keys of the nodes whose own edges are already recorded.
    """

    @classmethod
    def reachable_from(
        cls,
        plan_id: Any,
        references_by_identifier: dict[str, list[DependencyReference]],
        plan_directory: PlanDirectory | None,
    ) -> DependencyGraph:
        """
        Build the graph one plan's own items reach.

        :param plan_id: The validated plan's own id.
        :param references_by_identifier: Each of its items' parsed ``depends_on``.
        :param plan_directory: The plans a cross-plan reference resolves against.
        :return: The built graph.
        """
        graph = cls(plan_id=plan_id, plan_directory=plan_directory)
        for identifier, references in references_by_identifier.items():
            graph.add_node(identifier, None, references)
        return graph

    def find_cycle(self) -> list[str] | None:
        """
        Find one cycle in this graph, if any exists.

        :return: The cycle's node keys in order, starting from its earliest reached node
            and repeating it at the end, or ``None`` if the graph is acyclic.
        """
        found = next(iter(rustworkx.simple_cycles(self.graph)), None)
        if found is None:
            return None
        cycle = list(found)
        start = cycle.index(min(cycle))
        node_indices = [*cycle[start:], *cycle[:start], cycle[start]]
        return [self.graph[node_index] for node_index in node_indices]

    def add_node(
        self,
        node_key: str,
        holding_plan_id: str | None,
        references: list[DependencyReference],
    ) -> None:
        """
        Record one node's edges, then walk the foreign items it names.

        :param node_key: This node's key in the graph.
        :param holding_plan_id: The plan whose manifest wrote *references*, or ``None``
            for the validated plan itself.
        :param references: That node's own parsed ``depends_on``.
        """
        if node_key in self.walked_keys:
            return
        self.walked_keys.add(node_key)
        node_index = self.index_of(node_key)
        for reference in references:
            target_index = self.index_of(self.key_of(reference, holding_plan_id))
            self.graph.add_edge(node_index, target_index, None)
        for reference in references:
            self._add_node_in_another_plan(reference, holding_plan_id)

    def index_of(self, node_key: str) -> int:
        """
        The index of one node in :attr:`graph`, adding the node when it is reached for
        the first time.

        :param node_key: The node's key.
        """
        if node_key not in self.node_indices_by_key:
            self.node_indices_by_key[node_key] = self.graph.add_node(node_key)
        return self.node_indices_by_key[node_key]

    def key_of(
        self, reference: DependencyReference, holding_plan_id: str | None
    ) -> str:
        """
        The graph key for one reference.

        :param reference: The reference to key.
        :param holding_plan_id: The plan whose manifest wrote it, or ``None`` for the
            validated plan itself.
        :return: A bare id for an item of the validated plan, the full ``<plan-
            id>/<item-id>`` reference otherwise.
        """
        target_plan_id = self._plan_holding(reference, holding_plan_id)
        if target_plan_id is None:
            return reference.item_identifier
        return DependencyReference(
            item_identifier=reference.item_identifier, plan_id=target_plan_id
        ).text

    def _add_node_in_another_plan(
        self, reference: DependencyReference, holding_plan_id: str | None
    ) -> None:
        """
        Walk one reference onwards, if it names an item of another plan.

        :param reference: One parsed ``depends_on`` entry.
        :param holding_plan_id: The plan whose manifest wrote it, or ``None`` for the
            validated plan itself.
        """
        if self.plan_directory is None:
            return
        target_plan_id = self._plan_holding(reference, holding_plan_id)
        if target_plan_id is None:
            return
        dependency = self.plan_directory.resolve(
            DependencyReference(
                item_identifier=reference.item_identifier, plan_id=target_plan_id
            )
        )
        if not isinstance(dependency, ResolvedDependency):
            return
        self.add_node(
            self.key_of(reference, holding_plan_id),
            target_plan_id,
            [
                DependencyReference.from_text(entry)
                for entry in dependency.item.depends_on
            ],
        )

    def _plan_holding(
        self, reference: DependencyReference, holding_plan_id: str | None
    ) -> str | None:
        """
        Which other plan holds the item one reference names.

        :param reference: The reference to place.
        :param holding_plan_id: The plan whose manifest wrote it, or ``None`` for the
            validated plan itself.
        :return: That plan's id, or ``None`` when the item belongs to the plan being
            validated.
        """
        target_plan_id = reference.plan_id or holding_plan_id
        if target_plan_id == self.plan_id:
            return None
        return target_plan_id


# %% the validator


@dataclass
class PlanValidator:
    """
    Checks one freshly loaded plan.yaml against the schema rules plan-create is required
    to produce manifests that pass.

    It reads the loaded content rather than a :class:`Plan`, so partially malformed
    input still yields every problem it carries.
    """

    manifest: Any
    """
    The plan.yaml content, as ``yaml.safe_load`` returned it.
    """

    plan_directory: PlanDirectory | None = None
    """The other plans a ``depends_on`` entry may name, or ``None`` when only
    this plan's own items are available - in which case a cross-plan entry is
    a problem rather than a free pass."""

    checkout_repository: Repository | None = None
    """
    The repository the ``origin`` of the checkout saving the plan names, or ``None``
    when no save is being checked.
    """

    saved_item_identifiers: frozenset[str] | None = None
    """
    The items the plan's saved copy holds when a save is being checked, else ``None``.

    An item outside it is new and must carry a ``recommended_model``.
    """

    configuration: ValidationConfiguration = field(
        default_factory=lambda: ValidationConfiguration()
    )
    """
    What the playbook configures about the rules; the default playbook's, unless the
    caller passes the playbook it runs.
    """

    @cached_property
    def item_checks(self) -> tuple[ItemCheck, ...]:
        """
        The rules each item follows, in the order their problems are reported.
        """
        return tuple(
            check(self)
            for check in (
                TrackCheck,
                StatusCheck,
                RecommendedModelCheck,
                KindCheck,
                ItemFocusCheck,
                NewItemRequirementCheck,
                DependsOnCheck,
                ExternalDependenciesCheck,
                BlockersCheck,
            )
        )

    def validate(self) -> None:
        """
        Check every rule.

        :raises PlanValidationError: If any rule is violated, carrying every problem
            found.
        """
        problems = self.problems
        if problems:
            raise PlanValidationError(problems)

    @property
    def problems(self) -> list[ValidationProblem]:
        """
        Every rule the manifest violates, empty when it passes validation.
        """
        if not isinstance(self.manifest, dict):
            return [InvalidManifestRoot(self.manifest)]
        return [
            *self.schema_version_problems(),
            *self.landed_item_count_problems(),
            *self.duplicate_identifier_problems(),
            *self.shared_branch_problems(),
            *self.removed_item_problems(),
            *self.plan_focus_problems(),
            *(problem for item in self.items for problem in self.item_problems(item)),
            *self.cycle_problems(),
            *self.wave_problems(),
            *self.repository_problems(),
        ]

    @property
    def plan_id(self) -> Any:
        """
        The validated plan's own id.
        """
        return self.manifest.get(ManifestKey.IDENTIFIER.key)

    @property
    def items(self) -> list[dict[str, Any]]:
        """
        The manifest's items, as loaded.
        """
        return self.manifest.get(ManifestKey.ITEMS.key, [])

    @cached_property
    def item_identifiers(self) -> list[str]:
        """
        Every item's effective id, in manifest order, duplicates included.
        """
        return [self.identifier_of(item) for item in self.items]

    @cached_property
    def track_identifiers(self) -> set[str]:
        """
        Every declared track's id.
        """
        return {
            track[ManifestKey.IDENTIFIER.key]
            for track in self.manifest.get(ManifestKey.TRACKS.key, [])
        }

    @cached_property
    def wave_identifiers(self) -> set[str]:
        """
        Every declared wave's id.
        """
        return {
            wave[ManifestKey.IDENTIFIER.key]
            for wave in self.manifest.get(ManifestKey.WAVES.key, [])
        }

    def identifier_of(self, item: dict[str, Any]) -> str:
        """
        One item's effective id: its ``id``, else its ``branch``.

        :param item: The item, as loaded.
        """
        return item.get(ManifestKey.IDENTIFIER.key) or item.get(ManifestKey.BRANCH.key)

    def schema_version_problems(self) -> list[ValidationProblem]:
        """
        The problem with the manifest's ``schema_version``, if any.
        """
        schema_version = self.manifest.get(ManifestKey.SCHEMA_VERSION.key)
        if schema_version == InvalidSchemaVersion.supported_version:
            return []
        return [InvalidSchemaVersion(schema_version)]

    def landed_item_count_problems(self) -> list[ValidationProblem]:
        """
        The problem with the manifest's ``landed_item_count``, if any.
        """
        landed_item_count = self.manifest.get(ManifestKey.LANDED_ITEM_COUNT.key, 0)
        if (
            isinstance(landed_item_count, int)
            and not isinstance(landed_item_count, bool)
            and landed_item_count >= 0
        ):
            return []
        return [InvalidLandedItemCount(landed_item_count)]

    def duplicate_identifier_problems(self) -> list[ValidationProblem]:
        """
        The problem of two items sharing an effective id, if any.
        """
        duplicate_identifiers = sorted(
            identifier
            for identifier, count in Counter(self.item_identifiers).items()
            if count > 1
        )
        if not duplicate_identifiers:
            return []
        return [DuplicateItemId(duplicate_identifiers)]

    def shared_branch_problems(self) -> list[ValidationProblem]:
        """
        One problem per branch that more than one item names, counting the items of the
        other plans when they are available.
        """
        claiming_items: dict[str, list[str]] = {}
        for item in self.items:
            branch = item.get(ManifestKey.BRANCH.key)
            if isinstance(branch, str) and branch:
                claiming_items.setdefault(branch, []).append(self.identifier_of(item))
        references_by_branch = (
            self.plan_directory.references_by_branch if self.plan_directory else {}
        )
        problems: list[ValidationProblem] = []
        for branch, identifiers in claiming_items.items():
            other_plans_items = [
                reference.text
                for reference in references_by_branch.get(branch, [])
                if reference.plan_id != self.plan_id
            ]
            if len(identifiers) + len(other_plans_items) > 1:
                problems.append(
                    SharedBranch(branch, [*identifiers, *other_plans_items])
                )
        return problems

    def removed_item_problems(self) -> list[ValidationProblem]:
        """
        :return: A problem for each item the save removes that another plan's item
            still names; none when no save is being checked.
        """
        if self.saved_item_identifiers is None or self.plan_directory is None:
            return []
        problems: list[ValidationProblem] = []
        for identifier in sorted(
            self.saved_item_identifiers - set(self.item_identifiers)
        ):
            reference = DependencyReference(identifier, self.plan_id).text
            named_by = self.plan_directory.items_naming(reference)
            if named_by:
                problems.append(RemovedItemStillNamed(reference, named_by))
        return problems

    def is_new_item(self, item_identifier: str) -> bool:
        """
        :param item_identifier: An item's effective id.
        :return: Whether a save is being checked and the saved plan lacks that item.
        """
        return (
            self.saved_item_identifiers is not None
            and item_identifier not in self.saved_item_identifiers
        )

    def item_problems(self, item: dict[str, Any]) -> list[ValidationProblem]:
        """
        Every problem one item carries, under each of :attr:`item_checks`.

        :param item: The item, as loaded.
        """
        item_identifier = self.identifier_of(item)
        return [
            problem
            for check in self.item_checks
            for problem in check.problems(item, item_identifier)
        ]

    def plan_focus_problems(self) -> list[ValidationProblem]:
        """
        :return: A problem for a plan ``focus`` that is no list, or for each entry the
            configuration does not accept.
        """
        focus = self.manifest.get(ManifestKey.FOCUS.key)
        if focus is None:
            return []
        if not isinstance(focus, list):
            return [InvalidFocus(focus, None)]
        return [
            UnknownManifestValue(ManifestKey.FOCUS, entry, None)
            for entry in focus
            if not self.configuration.accepts_focus(entry)
        ]

    def dependency_problem(
        self, item_identifier: str, entry: Any
    ) -> ValidationProblem | None:
        """
        Check one ``depends_on`` entry.

        :param item_identifier: The depending item's effective id.
        :param entry: The entry, exactly as the manifest wrote it.
        :return: The problem the entry carries, or ``None`` if it resolves.
        """
        if not isinstance(entry, str):
            return UnknownDependency(item_identifier, entry)
        reference = DependencyReference.from_text(entry)
        if not reference.is_well_formed:
            return MalformedDependencyReference(item_identifier, entry)
        if not reference.names_another_plan:
            if reference.item_identifier in self.item_identifiers:
                return None
            return UnknownDependency(item_identifier, entry)
        if reference.plan_id == self.plan_id:
            return SelfPlanReference(item_identifier, entry)
        if self.plan_directory is None:
            return MissingPlanDirectory(item_identifier, entry)
        if self.plan_directory.plan(reference.plan_id) is None:
            return UnknownDependencyPlan(item_identifier, entry)
        if not isinstance(self.plan_directory.resolve(reference), ResolvedDependency):
            return UnknownDependency(item_identifier, entry)
        return None

    def cycle_problems(self) -> list[ValidationProblem]:
        """
        The problem of a ``depends_on`` chain looping back on itself, if one reachable
        from this plan's items does.
        """
        references_by_identifier = {
            self.identifier_of(item): [
                DependencyReference.from_text(entry)
                for entry in item.get(ManifestKey.DEPENDS_ON.key) or []
                if isinstance(entry, str)
            ]
            for item in self.items
            if isinstance(item.get(ManifestKey.DEPENDS_ON.key) or [], list)
        }
        cycle = DependencyGraph.reachable_from(
            self.plan_id, references_by_identifier, self.plan_directory
        ).find_cycle()
        if cycle is None:
            return []
        return [DependencyCycle(cycle)]

    def wave_problems(self) -> list[ValidationProblem]:
        """
        Every track whose ``wave`` names no declared wave.
        """
        return [
            UnknownWave(
                track[ManifestKey.IDENTIFIER.key], track.get(ManifestKey.WAVE.key)
            )
            for track in self.manifest.get(ManifestKey.TRACKS.key, [])
            if track.get(ManifestKey.WAVE.key) not in self.wave_identifiers
        ]

    def repository_problems(self) -> list[ValidationProblem]:
        """
        The problem of the plan being saved from a checkout of another repository than
        the one its ``default_repository`` names, if it is.
        """
        default_repository = self.manifest.get(ManifestKey.DEFAULT_REPOSITORY.key)
        if (
            self.checkout_repository is None
            or not isinstance(default_repository, str)
            or not Repository.is_full_name(default_repository)
        ):
            return []
        if (
            default_repository.casefold()
            == self.checkout_repository.full_name.casefold()
        ):
            return []
        return [
            PlanInAnotherRepository(
                self.plan_id,
                Repository.parse(default_repository),
                self.checkout_repository,
            )
        ]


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
    A new item has a ``recommended_model``, and any item's is a :class:`ModelAlias`.
    """

    def problems(
        self, item: dict[str, Any], item_identifier: str
    ) -> list[ValidationProblem]:
        recommended_model = item.get(ManifestKey.RECOMMENDED_MODEL.key)
        if recommended_model is None:
            if self.validator.is_new_item(item_identifier):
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
