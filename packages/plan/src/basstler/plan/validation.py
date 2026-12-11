"""
Checks a freshly loaded plan.yaml against the schema rules in plan-schema.md, reporting
every :class:`~basstler.plan.exceptions.ValidationProblem` it carries at once.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from basstler.github.repository import Repository
from basstler.plan.dependencies import (
    DependencyReference,
    ItemReference,
    PlanDirectory,
    PlanReference,
    UnresolvedDependency,
)
from basstler.plan.dependency_graph import DependencyGraph
from basstler.plan.exceptions import (
    DependencyCycle,
    DuplicateItemId,
    InvalidFocus,
    InvalidLandedItemCount,
    InvalidManifestRoot,
    InvalidSchemaVersion,
    ItemDependsOnOwnPlan,
    MalformedDependencyReference,
    MalformedExperiment,
    MissingPlanDirectory,
    PlanInAnotherRepository,
    PlanValidationError,
    RemovedItemStillNamed,
    SelfPlanReference,
    SharedBranch,
    UnknownDependency,
    UnknownDependencyPlan,
    UnknownWave,
    ValidationProblem,
)
from basstler.plan.item_checks import (
    BlockersCheck,
    DependsOnCheck,
    DifficultyCheck,
    ExperimentCheck,
    ExternalDependenciesCheck,
    ItemCheck,
    ItemFocusCheck,
    KindCheck,
    NewItemRequirementCheck,
    RecommendedModelCheck,
    SizeCheck,
    SourcesCheck,
    StatusCheck,
    TrackCheck,
    VerdictCheck,
    VerdictMarkCheck,
)
from basstler.plan.model import ManifestKey
from basstler.plan.validation_configuration import ValidationConfiguration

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

    An item outside it is new and must carry a ``difficulty``.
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
                DifficultyCheck,
                RecommendedModelCheck,
                KindCheck,
                ItemFocusCheck,
                SizeCheck,
                NewItemRequirementCheck,
                DependsOnCheck,
                ExternalDependenciesCheck,
                BlockersCheck,
                SourcesCheck,
                ExperimentCheck,
                VerdictMarkCheck,
                VerdictCheck,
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
            *self.plan_experiment_problems(),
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
            reference = ItemReference(
                item_identifier=identifier, plan_id=self.plan_id
            ).text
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
        :return: A problem for a plan ``focus`` that is no list of area names.
        """
        focus = self.manifest.get(ManifestKey.FOCUS.key)
        if focus is None:
            return []
        if isinstance(focus, list) and all(isinstance(entry, str) for entry in focus):
            return []
        return [InvalidFocus(focus, None)]

    def plan_experiment_problems(self) -> list[ValidationProblem]:
        """
        :return: A problem for a plan ``experiment`` that lists no questions.
        """
        experiment = self.manifest.get(ManifestKey.EXPERIMENT.key)
        if experiment is None:
            return []
        problem = MalformedExperiment.from_experiment(experiment, None)
        return [] if problem is None else [problem]

    def names_experiment(self, entry: str) -> bool:
        """
        :param entry: A ``depends_on`` entry, as the manifest wrote it.
        :return: Whether it names an item or a plan marked as an experiment.
        """
        reference = DependencyReference.from_text(entry)
        if not reference.names_another_plan:
            return any(
                self.identifier_of(item) == entry
                and MalformedExperiment.from_experiment(
                    item.get(ManifestKey.EXPERIMENT.key), None
                )
                is None
                for item in self.items
            )
        if self.plan_directory is None:
            return False
        return self.plan_directory.resolve(reference).names_experiment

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
            if entry in self.item_identifiers:
                return None
            return UnknownDependency(item_identifier, entry)
        if reference.plan_id == self.plan_id and isinstance(reference, PlanReference):
            return ItemDependsOnOwnPlan(item_identifier, entry)
        if reference.plan_id == self.plan_id:
            return SelfPlanReference(item_identifier, entry)
        if self.plan_directory is None:
            return MissingPlanDirectory(item_identifier, entry)
        if self.plan_directory.plan(reference.plan_id) is None:
            return UnknownDependencyPlan(item_identifier, entry)
        if isinstance(self.plan_directory.resolve(reference), UnresolvedDependency):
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
