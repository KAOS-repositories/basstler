"""
What a ``depends_on`` entry names: the entry parsed, the item or plan it resolves to - in
this plan or, through a plans directory, in another - and its readiness.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import yaml

from basstler.class_property import classproperty
from basstler.github.pull_request_state import LivePullRequests, LiveState
from basstler.github.repository import PullRequestReference, Repository
from basstler.plan.model import PlanDocument, PlanItem, PlanManifest
from basstler.plan.structure import Item, Plan, PlannedWork
from basstler.text_file import TextFile

# %% references


@dataclass(frozen=True, kw_only=True)
class DependencyReference(ABC):
    """
    One parsed ``depends_on`` entry: an item, or every item of another plan.
    """

    plan_id: str | None = None
    """
    The plan the entry names, or ``None`` when it named none.
    """

    @classproperty
    def separator(cls) -> str:
        """
        Separates the plan id from what the entry names within that plan.

        Neither kebab-case id can contain it, so a bare entry keeps meaning an item of
        the plan it is written in.
        """
        return "/"

    @classmethod
    def from_text(cls, text: str) -> DependencyReference:
        """
        Parse one raw ``depends_on`` entry.

        :param text: The entry as written in the manifest.
        :return: The parsed reference, whose :attr:`is_well_formed` says whether the
            text was a reference at all.
        """
        plan_id, separator, named = text.partition(cls.separator)
        if not separator:
            return ItemReference(item_identifier=plan_id)
        if named == PlanReference.every_item:
            return PlanReference(plan_id=plan_id)
        return ItemReference(item_identifier=named, plan_id=plan_id)

    @classmethod
    def read_other_plans(
        cls, *, plan_identifier: str, entries: Iterable[str]
    ) -> set[str]:
        """
        :param plan_identifier: The plan the entries are written in.
        :param entries: Raw ``depends_on`` entries.
        :return: The ids of the plans other than *plan_identifier* the entries name.
        """
        references = (cls.from_text(entry) for entry in entries)
        return {
            reference.plan_id
            for reference in references
            if reference.plan_id is not None and reference.plan_id != plan_identifier
        }

    @property
    @abstractmethod
    def text(self) -> str:
        """
        The entry as a manifest writes it.
        """

    @abstractmethod
    def written_in(self, plan_id: str | None) -> DependencyReference:
        """
        :param plan_id: The plan whose manifest is to write this reference.
        :return: This reference as that manifest writes it: a bare id for an item of
            that plan.
        """

    @property
    def names_another_plan(self) -> bool:
        """
        Whether this reference reaches outside the plan it is written in.
        """
        return self.plan_id is not None

    @property
    def is_well_formed(self) -> bool:
        """
        Whether every part is present and none carries a further separator - a third
        segment would have to name a plan inside a plan, which means nothing.
        """
        return all(part and self.separator not in part for part in self.named_parts)

    @property
    @abstractmethod
    def named_parts(self) -> list[str]:
        """
        The ids the entry is made of, plan first.
        """

    @abstractmethod
    def qualified_in(self, plan_id: str) -> DependencyReference:
        """
        :param plan_id: The plan whose manifest wrote this reference.
        :return: This reference naming the plan it reaches into.
        """

    @abstractmethod
    def resolve_in(self, plan: Plan) -> Dependency:
        """
        :param plan: The plan this reference names.
        :return: What the reference names within it.
        """

    @abstractmethod
    def named_items(self, manifest: PlanManifest) -> list[PlanItem]:
        """
        :param manifest: The manifest of the plan this reference names.
        :return: Every item the reference names within it, in manifest order.
        """


@dataclass(frozen=True, kw_only=True)
class ItemReference(DependencyReference):
    """
    A ``depends_on`` entry naming one item: of the plan it is written in, or ``<plan-
    id>/<item-id>`` of another.
    """

    item_identifier: str
    """
    The referenced item's own id.
    """

    @property
    def text(self) -> str:
        if self.plan_id is None:
            return self.item_identifier
        return f"{self.plan_id}{self.separator}{self.item_identifier}"

    def written_in(self, plan_id: str | None) -> ItemReference:
        if self.plan_id != plan_id:
            return self
        return ItemReference(item_identifier=self.item_identifier)

    @property
    def named_parts(self) -> list[str]:
        if self.plan_id is None:
            return [self.item_identifier]
        return [self.plan_id, self.item_identifier]

    def qualified_in(self, plan_id: str) -> ItemReference:
        if self.plan_id is not None:
            return self
        return ItemReference(item_identifier=self.item_identifier, plan_id=plan_id)

    def resolve_in(self, plan: Plan) -> Dependency:
        item = plan.items_by_identifier.get(self.item_identifier)
        if item is None:
            return UnresolvedDependency(reference=self)
        return ItemDependency(reference=self, item=item, plan=plan)

    def named_items(self, manifest: PlanManifest) -> list[PlanItem]:
        return [manifest.item_named(self.item_identifier)]


@dataclass(frozen=True, kw_only=True)
class PlanReference(DependencyReference):
    """
    A ``depends_on`` entry naming every item of another plan, as ``<plan-id>/*``.
    """

    plan_id: str
    """
    The plan depended on.
    """

    @classproperty
    def every_item(cls) -> str:
        """
        Stands after the separator for every item of the plan.
        """
        return "*"

    @property
    def text(self) -> str:
        return f"{self.plan_id}{self.separator}{self.every_item}"

    def written_in(self, plan_id: str | None) -> PlanReference:
        return self

    @property
    def named_parts(self) -> list[str]:
        return [self.plan_id]

    def qualified_in(self, plan_id: str) -> PlanReference:
        return self

    def resolve_in(self, plan: Plan) -> Dependency:
        return PlanDependency(reference=self, plan=plan)

    def named_items(self, manifest: PlanManifest) -> list[PlanItem]:
        return manifest.items


# %% dependencies


@dataclass(frozen=True)
class Dependency(ABC):
    """
    The role a plan or an item plays for the item whose ``depends_on`` entry names it.

    Every entry yields one dependency: one that names nothing is an
    :class:`UnresolvedDependency`.
    """

    reference: DependencyReference
    """
    The entry this dependency was read from.
    """

    @property
    @abstractmethod
    def target(self) -> PlannedWork | None:
        """
        The planned work the entry names, or ``None`` when nothing resolves it.
        """

    @property
    def is_in_another_plan(self) -> bool:
        """
        Whether this dependency lives outside the plan being rendered.
        """
        return self.reference.names_another_plan

    @property
    def title(self) -> str | None:
        """
        The title of what the entry names, or ``None`` when nothing resolves it.
        """
        return self.target.title if self.target is not None else None

    @property
    def names_experiment(self) -> bool:
        """
        Whether the entry names an experiment, which a verdict item decides on.
        """
        return self.target is not None and self.target.is_experiment

    @property
    @abstractmethod
    def live_state(self) -> LiveState | None:
        """
        The referenced item's live GitHub state as last classified, or ``None`` when the
        entry names no single item.
        """

    @property
    @abstractmethod
    def onward_references(self) -> list[DependencyReference]:
        """
        What the named target itself depends on, each reference naming its plan.
        """

    @property
    @abstractmethod
    def item_dependencies(self) -> list[ItemDependency]:
        """
        One dependency on each item the entry names, in manifest order.
        """

    @property
    @abstractmethod
    def pull_request_references(self) -> list[PullRequestReference]:
        """
        The pull request of every item the entry names that has one.
        """

    @property
    def is_deferred(self) -> bool:
        """
        Whether what the entry names is deferred, and so never unblocks its dependents.
        """
        return self.target is not None and self.target.is_deferred

    def is_ready_to_unblock_dependents(self) -> bool:
        """
        Whether a dependent item can safely start stacking its own branch on this
        dependency; never for an entry nothing resolves.
        """
        return self.target is not None and self.target.is_ready_to_unblock_dependents()

    def is_ready_for_dependent_review(self) -> bool:
        """
        Whether a dependent item's own pull request is worth reviewing behind this
        dependency; never for an entry nothing resolves.
        """
        return self.target is not None and self.target.is_ready_for_dependent_review()

    @abstractmethod
    def classify_live_state(
        self,
        live_pull_requests: LivePullRequests,
    ) -> None:
        """
        Fill in the live GitHub state of every item this dependency names, against the
        repository that item's own plan uses.

        :param live_pull_requests: What was read of the plans' repositories.
        """


@dataclass(frozen=True)
class ItemDependency(Dependency):
    """
    A ``depends_on`` entry that named an item, and the plan holding it.
    """

    item: Item
    """
    The item the entry names.
    """

    plan: Plan
    """
    The plan holding that item.
    """

    @property
    def target(self) -> Item:
        return self.item

    @property
    def repository(self) -> Repository:
        """
        The repository this dependency's pull request lives in.
        """
        return self.plan.repository_of(self.item)

    @property
    def live_state(self) -> LiveState:
        return self.item.live_state

    @property
    def item_dependencies(self) -> list[ItemDependency]:
        return [self]

    @property
    def onward_references(self) -> list[DependencyReference]:
        return [
            DependencyReference.from_text(entry).qualified_in(self.plan.id)
            for entry in self.item.depends_on
        ]

    @property
    def pull_request_references(self) -> list[PullRequestReference]:
        if self.item.pull_request_number is None:
            return []
        return [PullRequestReference(self.repository, self.item.pull_request_number)]

    @property
    def draft_pull_request(self) -> PullRequestReference | None:
        """
        The open draft pull request that alone keeps this dependency from unblocking its
        dependents, or ``None`` when no draft does.
        """
        if (
            self.item.live_state is not LiveState.OPEN_DRAFT
            or self.item.is_effectively_done()
        ):
            return None
        return PullRequestReference(self.repository, self.item.pull_request_number)

    def classify_live_state(
        self,
        live_pull_requests: LivePullRequests,
    ) -> None:
        self.item.live_state = LiveState.classify(
            self.item.pull_request_number,
            self.repository.full_name,
            live_pull_requests,
        )


@dataclass(frozen=True)
class PlanDependency(Dependency):
    """
    A ``depends_on`` entry that named every item of another plan.
    """

    plan: Plan
    """
    The plan depended on.
    """

    @property
    def target(self) -> Plan:
        return self.plan

    @property
    def item_dependencies(self) -> list[ItemDependency]:
        return [
            ItemDependency(
                reference=ItemReference(
                    item_identifier=item.identifier, plan_id=self.plan.id
                ),
                item=item,
                plan=self.plan,
            )
            for item in self.plan.items
        ]

    @property
    def live_state(self) -> None:
        return None

    @property
    def onward_references(self) -> list[DependencyReference]:
        return [dependency.reference for dependency in self.item_dependencies]

    @property
    def pull_request_references(self) -> list[PullRequestReference]:
        return [
            reference
            for dependency in self.item_dependencies
            for reference in dependency.pull_request_references
        ]

    def classify_live_state(
        self,
        live_pull_requests: LivePullRequests,
    ) -> None:
        for dependency in self.item_dependencies:
            dependency.classify_live_state(live_pull_requests)


@dataclass(frozen=True)
class UnresolvedDependency(Dependency):
    """A ``depends_on`` entry that named nothing - a plan, or an item, that
    doesn't exist.

    Never ready, in either sense: an entry nobody can resolve used to be
    skipped and so counted as satisfied, which handed a mistyped dependency's
    dependent a "Start now" button. :meth:`PlanValidator.validate` rejects such an
    entry outright, so one only reaches a reader that renders without
    validating first.
    """

    @property
    def target(self) -> None:
        return None

    @property
    def live_state(self) -> None:
        return None

    @property
    def onward_references(self) -> list[DependencyReference]:
        return []

    @property
    def item_dependencies(self) -> list[ItemDependency]:
        return []

    @property
    def pull_request_references(self) -> list[PullRequestReference]:
        return []

    def classify_live_state(
        self,
        live_pull_requests: LivePullRequests,
    ) -> None:
        """See :meth:`Dependency.classify_live_state` - nothing to classify,
        since this entry named no item."""


# %% resolution


@dataclass
class PlanDirectory:
    """
    The directory holding every plan's own ``<plan-id>/`` subdirectory - what a cross-
    plan ``depends_on`` entry resolves against.

    A manifest is read the first time a reference names its plan, and never
    otherwise: a plan that nothing here depends on is exactly as expensive as
    a plan that isn't in the directory at all, which is what keeps one plan's
    page from pulling in every other plan's contents.
    """

    directory: Path
    """
    Where the plans live, one subdirectory per plan, named by its id.
    """

    plans_by_id: dict[str, Plan] = field(default_factory=dict)
    """The manifests read so far, keyed by plan id - filled in on demand by
    :meth:`plan`, so a plan appears here only once something named it."""

    def plan(self, plan_id: str | None) -> Plan | None:
        """
        Look one plan up by id, reading its manifest the first time.

        :param plan_id: The plan's own ``id``, which is also its directory's name.
        :return: That plan, or ``None`` if the directory doesn't hold it.
        """
        if plan_id is None:
            return None
        if plan_id in self.plans_by_id:
            return self.plans_by_id[plan_id]
        manifest_path = self.directory / plan_id / PlanDocument.MANIFEST
        if not manifest_path.is_file():
            return None
        plan = Plan.from_mapping(yaml.safe_load(TextFile(manifest_path).read()))
        self.plans_by_id[plan_id] = plan
        return plan

    @cached_property
    def references_by_branch(self) -> dict[str, list[ItemReference]]:
        """
        Every item of every plan in the directory that names a branch, keyed by that
        branch; a manifest that is no mapping names none.
        """
        references: dict[str, list[ItemReference]] = {}
        for manifest_path in sorted(self.directory.glob(f"*/{PlanDocument.MANIFEST}")):
            manifest = PlanManifest.from_file(manifest_path)
            if not isinstance(manifest.content, dict):
                continue
            for item in manifest.items:
                if item.branch:
                    references.setdefault(item.branch, []).append(
                        ItemReference(
                            item_identifier=item.identifier,
                            plan_id=manifest.identifier,
                        )
                    )
        return references

    def items_naming(self, reference_text: str) -> list[str]:
        """
        :param reference_text: An entry naming another plan, as a manifest writes it.
        :return: Every item of a plan in the directory whose ``depends_on`` holds it, as
            ``<plan-id>/<item-id>``.
        """
        naming = []
        for manifest_path in sorted(self.directory.glob(f"*/{PlanDocument.MANIFEST}")):
            manifest = PlanManifest.from_file(manifest_path)
            if not isinstance(manifest.content, dict):
                continue
            naming.extend(
                ItemReference(
                    item_identifier=item.identifier, plan_id=manifest.identifier
                ).text
                for item in manifest.items
                if reference_text in item.dependencies
            )
        return naming

    def resolve(self, reference: DependencyReference) -> Dependency:
        """
        Resolve one cross-plan reference to what it names.

        :param reference: A reference naming another plan.
        :return: The resolved dependency, or an :class:`UnresolvedDependency` if the
            plan, or the item it names within, doesn't exist.
        """
        plan = self.plan(reference.plan_id)
        if plan is None:
            return UnresolvedDependency(reference=reference)
        return reference.resolve_in(plan)


@dataclass
class DependencyResolver:
    """
    Every ``depends_on`` entry one plan writes, resolved to what it names.

    The single place an entry becomes a dependency, so the readiness rule, the chips and
    the sidebar lists cannot disagree about what an entry means. Only the plans some
    entry actually names are read; the rest of the plans directory is never touched.
    """

    plan: Plan
    """
    The plan whose entries are being resolved.
    """

    plan_directory: PlanDirectory | None = None
    """
    The other plans an entry naming another plan resolves against, or ``None`` when only
    this plan's own items are available.
    """

    dependencies_by_reference: dict[str, Dependency] = field(init=False)
    """
    What each entry resolved to, keyed by the entry that names it: each of this plan's
    own items by its bare id, plus every entry its items write.
    """

    def __post_init__(self) -> None:
        self.dependencies_by_reference = {
            item.identifier: ItemDependency(
                reference=ItemReference(item_identifier=item.identifier),
                item=item,
                plan=self.plan,
            )
            for item in self.plan.items
        }
        for item in self.plan.items:
            self.dependencies_of(item)

    def resolve(self, dependency_identifier: str) -> Dependency:
        """
        Resolve one ``depends_on`` entry to what it names.

        :param dependency_identifier: The entry, as the manifest wrote it.
        :return: The dependency it names, or an :class:`UnresolvedDependency`
            when nothing does - never nothing at all, so no reader can skip
            past a mistyped entry as though the item had one dependency
            fewer.
        """
        known = self.dependencies_by_reference.get(dependency_identifier)
        if known is not None:
            return known
        reference = DependencyReference.from_text(dependency_identifier)
        resolved: Dependency = UnresolvedDependency(reference=reference)
        if reference.names_another_plan and self.plan_directory is not None:
            resolved = self.plan_directory.resolve(reference)
        self.dependencies_by_reference[dependency_identifier] = resolved
        return resolved

    def collect_plans_depended_on(self) -> list[str]:
        """
        :return: The ids of every plan :attr:`plan` depends on, directly or through
            another plan, sorted; a plan :attr:`plan_directory` lacks is named but not
            followed.
        """
        found: set[str] = set()
        pending = [self.plan]
        while pending:
            depending = pending.pop()
            named = (
                DependencyReference.read_other_plans(
                    plan_identifier=depending.id,
                    entries=(
                        entry for item in depending.items for entry in item.depends_on
                    ),
                )
                - found
                - {self.plan.id}
            )
            found |= named
            if self.plan_directory is None:
                continue
            pending.extend(
                depended_on
                for depended_on in map(self.plan_directory.plan, sorted(named))
                if depended_on is not None
            )
        return sorted(found)

    @property
    def pull_request_references(self) -> list[PullRequestReference]:
        """
        The pull request of every item an entry here names that has one, each once.
        """
        return list(
            dict.fromkeys(
                reference
                for dependency in self.dependencies_by_reference.values()
                for reference in dependency.pull_request_references
            )
        )

    def dependencies_of(self, item: Item) -> list[Dependency]:
        """
        Resolve one item's whole ``depends_on``.

        :param item: The depending item.
        :return: One dependency per entry, in the order the manifest wrote them.
        """
        return [self.resolve(entry) for entry in item.depends_on]

    def dependencies_are_ready(self, item: Item) -> bool:
        """
        :param item: The depending item.
        :return: Whether every dependency of the item is ready to build on; true for an
            item with none.
        """
        return all(
            dependency.is_ready_to_unblock_dependents()
            for dependency in self.dependencies_of(item)
        )

    def classify_live_states(
        self,
        live_pull_requests: LivePullRequests,
    ) -> None:
        """
        Fill in the live GitHub state of every item some entry here names, each against
        its own plan's repository.

        :param live_pull_requests: What was read of the plans' repositories.
        """
        for dependency in self.dependencies_by_reference.values():
            dependency.classify_live_state(live_pull_requests)
