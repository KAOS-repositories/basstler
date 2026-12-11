"""
The problems a plan.yaml can be invalid for, and the refusals a plan save ends with when
the plan changed since the session read it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from krrood.exceptions import DataclassException
from krrood.patterns.specificity_ranking import SpecificityRule

from basstler.class_property import classproperty
from basstler.exit_codes import CommandFailure, ManifestToolsExitCode
from basstler.github.repository import PullRequestReference, Repository
from basstler.plan.difficulty import ItemDifficulty
from basstler.plan.handover_options import PlanHandoverOption
from basstler.plan.model import DependencyReferenceSyntax, ManifestKey

if TYPE_CHECKING:
    from basstler.plan.merge import PlanPart

# %% the plan changed since it was read


@dataclass
class ConcurrentEditError(CommandFailure, DataclassException, RuntimeError):
    """
    Raised when another writer changed a part of the plan the session also changed,
    since the session read it, to a different value.
    """

    @classproperty
    def exit_code(cls) -> ManifestToolsExitCode:
        """:return: The status this kind of error ends a command with."""
        return ManifestToolsExitCode.CHANGED_SINCE_READ

    plan_identifier: str
    """
    The plan being saved.
    """

    parts: tuple[PlanPart, ...]
    """
    Every part both writers changed, in the order the plan holds them.
    """

    def error_message(self) -> str:
        return (
            f"plan {self.plan_identifier!r} changed since it was read, in parts this "
            f"save also changes: {', '.join(part.description for part in self.parts)}"
        )

    def suggest_correction(self) -> str:
        return (
            "Read the plan again, apply the edit to what is there now, and save that."
        )


@dataclass
class PlanRemovedSinceReadError(CommandFailure, DataclassException, RuntimeError):
    """
    Raised when the plan the session read is no longer on the notes branch.
    """

    @classproperty
    def exit_code(cls) -> ManifestToolsExitCode:
        """:return: The status this kind of error ends a command with."""
        return ManifestToolsExitCode.CHANGED_SINCE_READ

    plan_identifier: str
    """
    The plan being saved.
    """

    def error_message(self) -> str:
        return (
            f"plan {self.plan_identifier!r} was removed from the notes branch since it "
            "was read"
        )

    def suggest_correction(self) -> str:
        return (
            "A plan is removed once every item has landed; check the notes branch "
            "before saving it again."
        )


@dataclass
class MergeDisagreesError(CommandFailure, DataclassException, RuntimeError):
    """
    Raised when the merged manifest does not read back as the merge decided, so writing
    it would change parts neither writer changed.
    """

    @classproperty
    def exit_code(cls) -> ManifestToolsExitCode:
        """:return: The status this kind of error ends a command with."""
        return ManifestToolsExitCode.MERGE_DISAGREES

    plan_identifier: str
    """
    The plan being saved.
    """

    parts: tuple[PlanPart, ...]
    """
    Every part whose merged value differs from the one the merge chose.
    """

    def error_message(self) -> str:
        return (
            f"merging the save of plan {self.plan_identifier!r} would change "
            f"{', '.join(part.description for part in self.parts)} unexpectedly"
        )

    def suggest_correction(self) -> str:
        return (
            "Save from a fresh read of the plan, so there is nothing to merge, and "
            "report the manifest that failed to merge."
        )


# %% the repository's rules


@dataclass
class UnknownRepositoryRuleError(DataclassException, LookupError):
    """
    Raised when a rule is asked for that the repository's rules do not hold.
    """

    identifier: str
    """
    The id that was asked for.
    """

    known_identifiers: tuple[str, ...]
    """
    The ids the repository's rules hold, in order.
    """

    def error_message(self) -> str:
        return f"the repository's plan rules hold no rule {self.identifier!r}"

    def suggest_correction(self) -> str:
        return f"Use one of: {', '.join(self.known_identifiers) or 'none yet'}."


# %% the plan's tracking issue


@dataclass
class TrackingIssueAlreadyRecordedError(DataclassException, RuntimeError):
    """
    Raised when a tracking issue is to be opened for a plan that already records one.
    """

    plan_identifier: str
    """
    The plan's id.
    """

    tracking_issue: int
    """
    The number of the tracking issue the plan records.
    """

    def error_message(self) -> str:
        return (
            f"plan {self.plan_identifier!r} already records tracking issue "
            f"#{self.tracking_issue}"
        )

    def suggest_correction(self) -> str:
        return (
            "Use the recorded issue, or remove tracking_issue from the plan first if "
            "that issue is gone."
        )


# %% plan validation


@dataclass
class ValidationProblem(DataclassException):
    """A single problem found while validating a plan.yaml - see plan-schema.md.

    One subclass per validation rule, carrying the fields that rule cares about;
    :class:`PlanValidator` raises them together as one :class:`PlanValidationError`.
    """

    def suggest_correction(self) -> str:
        """
        No validation rule suggests a correction of its own.
        """
        return ""

    @property
    def item_blocker(self) -> str | None:
        """
        What the plan's page shows as a blocker on the offending item, which publishes
        the plan anyway; ``None`` when the problem leaves the plan out.
        """
        return None


@dataclass
class InvalidManifestRoot(ValidationProblem):
    """The manifest didn't parse to a mapping - an empty file (``yaml.safe_load``
    returns ``None``) or a manifest whose top level is a list or scalar."""

    actual_value: Any
    """
    Whatever the manifest actually parsed to.
    """

    def error_message(self) -> str:
        return f"plan.yaml must parse to a mapping, got {type(self.actual_value).__name__}: {self.actual_value!r}"


@dataclass
class InvalidSchemaVersion(ValidationProblem):
    """
    The manifest's ``schema_version`` is missing or not :attr:`supported_version`.
    """

    actual_value: Any
    """
    Whatever ``schema_version`` actually held.
    """

    @classproperty
    def supported_version(cls) -> int:
        """
        The only ``schema_version`` a plan.yaml may declare.
        """
        return 1

    def error_message(self) -> str:
        return (
            f"schema_version must be {self.supported_version}, "
            f"got {self.actual_value!r}"
        )


@dataclass
class InvalidLandedItemCount(ValidationProblem):
    """
    The manifest's ``landed_item_count`` is not a whole number of at least zero.
    """

    actual_value: Any
    """
    Whatever ``landed_item_count`` actually held.
    """

    def error_message(self) -> str:
        return (
            f"landed_item_count must be a whole number of at least 0, "
            f"got {self.actual_value!r}"
        )


@dataclass
class DuplicateItemId(ValidationProblem):
    """
    Two or more items resolve to the same effective id.
    """

    duplicate_identifiers: list[str]
    """
    Every identifier that occurred more than once.
    """

    def error_message(self) -> str:
        return f"duplicate item id(s): {sorted(self.duplicate_identifiers)}"


@dataclass
class SharedBranch(ValidationProblem):
    """
    More than one item names the same branch, though a branch carries the work of
    exactly one item.
    """

    branch: str
    """
    The branch named more than once.
    """

    claiming_items: list[str]
    """
    Every item naming it: a bare id for an item of the validated plan, a ``<plan-
    id>/<item- id>`` reference for one in another plan.
    """

    def error_message(self) -> str:
        return (
            f"branch {self.branch!r} is named by several items: {self.claiming_items}"
        )

    def suggest_correction(self) -> str:
        """
        Unlike :meth:`ValidationProblem.suggest_correction`, names the item to keep the
        branch on.
        """
        return (
            "Keep the branch on the one item that owns it; fold each other item into "
            "it, or leave the branch off that item and say in its notes that it lands "
            "there."
        )


@dataclass
class RemovedItemStillNamed(ValidationProblem):
    """
    A save removes an item that another plan's item still names.
    """

    reference_text: str
    """
    The removed item, as ``<plan-id>/<item-id>``.
    """

    named_by: list[str]
    """
    Each other plan's item naming it, as ``<plan-id>/<item-id>``.
    """

    def error_message(self) -> str:
        return f"{self.reference_text!r} is removed but still named by {self.named_by}"

    def suggest_correction(self) -> str:
        return (
            "point each of them at the item's new <plan-id>/<item-id>, or drop it "
            "there, and save them before removing it; mark a finished item done instead"
        )


@dataclass
class UnknownTrack(ValidationProblem):
    """
    An item's ``track`` doesn't resolve to a declared track.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    track: Any
    """
    Whatever ``track`` actually held.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} has unknown track {self.track!r}"


@dataclass
class UnknownStatus(ValidationProblem):
    """
    An item's ``status`` isn't one of :class:`ItemStatus`'s values.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    status: Any
    """
    Whatever ``status`` actually held.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} has unknown status {self.status!r}"


@dataclass
class UnknownRecommendedModel(ValidationProblem):
    """
    The model an item recorded in place of a difficulty isn't one of
    :class:`ModelAlias`'s values.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    recommended_model: Any
    """
    Whatever ``recommended_model`` actually held.
    """

    def error_message(self) -> str:
        return (
            f"item {self.item_identifier!r} has unknown recommended_model "
            f"{self.recommended_model!r}"
        )


@dataclass
class UnknownManifestValue(ValidationProblem):
    """
    A ``kind``, ``focus``, ``size``, ``verdict`` or ``difficulty`` holds a value outside
    those it accepts.
    """

    key: ManifestKey
    """
    The key holding the value.
    """

    value: Any
    """
    Whatever the key actually held.
    """

    item_identifier: str | None
    """
    The offending item's effective id, or ``None`` when the plan itself holds it.
    """

    def error_message(self) -> str:
        owner = (
            "the plan" if self.item_identifier is None else repr(self.item_identifier)
        )
        return f"{owner} has unknown {self.key.key} {self.value!r}"


@dataclass
class MissingRequiredKey(ValidationProblem):
    """
    A new item lacks a key the playbook requires of new items.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    key: ManifestKey
    """
    The key the item must set.
    """

    def error_message(self) -> str:
        return f"new item {self.item_identifier!r} has no {self.key.key}"

    def suggest_correction(self) -> str:
        return (
            f"set {self.key.key} in plan.yaml (see plugin/skills/plan-create/"
            "plan-schema.md), or leave it out of the playbook's new item requirements"
        )


@dataclass
class InvalidFocus(ValidationProblem):
    """
    A plan's ``focus`` is not a list of area names, or an item's is neither an area name
    nor a list.
    """

    value: Any
    """
    Whatever ``focus`` actually held.
    """

    item_identifier: str | None
    """
    The offending item's effective id, or ``None`` when the plan itself holds it.
    """

    def error_message(self) -> str:
        owner = (
            "the plan" if self.item_identifier is None else repr(self.item_identifier)
        )
        return f"{owner} has a focus of the wrong shape: {self.value!r}"

    def suggest_correction(self) -> str:
        if self.item_identifier is None:
            return "write the plan's focus as a list, one area name per entry"
        return "give the item the name of the one area it serves"


@dataclass
class ItemServesSeveralAreas(ValidationProblem):
    """
    An item's ``focus`` lists several areas, where an item serves one.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    areas: list[Any]
    """
    The areas the item's ``focus`` lists.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} serves several areas: {self.areas!r}"

    def suggest_correction(self) -> str:
        return (
            "split the item into one item per area, each doing that area's part of the "
            "work; never drop areas until one is left, which hides work the item still "
            "does"
        )


@dataclass
class MissingDifficulty(ValidationProblem):
    """
    A new item carries no ``difficulty``.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    def error_message(self) -> str:
        return f"new item {self.item_identifier!r} has no difficulty"

    def suggest_correction(self) -> str:
        """
        Unlike :meth:`ValidationProblem.suggest_correction`, names the difficulties and
        where one is set.
        """
        return (
            f"judge how hard the item is ({', '.join(ItemDifficulty)}; see "
            "plugin/skills/plan-recommend-models/difficulty.md): set "
            "difficulty in plan.yaml, or pass --difficulty to "
            "basstler.plan.item_bootstrap's record or update"
        )


@dataclass
class InvalidDependsOn(ValidationProblem):
    """
    An item's ``depends_on`` isn't a list.

    A plain string is iterable character-by-character in Python, so without this check a
    string ``depends_on`` would silently be misread as one dependency per character
    instead of failing loudly.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    actual_type: type
    """
    The type ``depends_on`` actually held, instead of ``list``.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} depends_on must be a list, got {self.actual_type.__name__}"


@dataclass
class InvalidBlockers(ValidationProblem):
    """
    An item's ``blockers`` isn't a list.

    A plain string is iterable character-by-character in Python, so without this check a
    string ``blockers`` would silently be misread as one blocker per character instead
    of failing loudly.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    actual_type: type
    """
    The type ``blockers`` actually held, instead of ``list``.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} blockers must be a list, got {self.actual_type.__name__}"


@dataclass
class InvalidExternalDependencies(ValidationProblem):
    """
    An item's ``external_dependencies`` isn't a list of records of items left out of the
    plan's handover.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    actual: Any
    """
    The list, or the entry of it, that is not what ``external_dependencies`` holds.
    """

    def error_message(self) -> str:
        return (
            f"item {self.item_identifier!r} external_dependencies must be a list of "
            f"records of the items stacked on, got {self.actual!r}"
        )


@dataclass
class InvalidSources(ValidationProblem):
    """
    An item's ``sources`` isn't a list of pages, each with a title and a web address.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    actual: Any
    """
    The list, or the entry of it, that is not what ``sources`` holds.
    """

    def error_message(self) -> str:
        return (
            f"item {self.item_identifier!r} sources must be a list of pages, each with "
            f"a title, an http or https url and optionally its relevance, got "
            f"{self.actual!r}"
        )


@dataclass
class UnknownDependency(ValidationProblem):
    """
    An item's ``depends_on`` names an id that doesn't resolve to another item.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    dependency_identifier: str
    """
    The unresolvable id named in ``depends_on``.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} depends_on unknown id {self.dependency_identifier!r}"


@dataclass
class UnknownDependencyPlan(ValidationProblem):
    """
    An item's ``depends_on`` names a plan that isn't in the plans directory.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    dependency_identifier: str
    """
    The whole reference, as the manifest wrote it.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} depends_on {self.dependency_identifier!r}, whose plan is not in the plans directory"


@dataclass
class SelfPlanReference(ValidationProblem):
    """
    An item's ``depends_on`` qualifies an id with this plan's own id.

    The bare id already names that item, so admitting the qualified form would give one
    edge two spellings.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    dependency_identifier: str
    """
    The whole reference, as the manifest wrote it.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} depends_on {self.dependency_identifier!r}, which is this plan - name it by its bare id"


@dataclass
class ItemDependsOnOwnPlan(ValidationProblem):
    """
    An item's ``depends_on`` names every item of the plan holding it.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    dependency_identifier: str
    """
    The whole reference, as the manifest wrote it.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} depends_on {self.dependency_identifier!r}, which is the plan holding it - an item can depend on every item of another plan only"


@dataclass
class MalformedExperiment(ValidationProblem, SpecificityRule, ABC):
    """
    A plan's or an item's ``experiment`` does not list the questions it answers; each
    subclass is one way it fails to.
    """

    value: Any
    """
    Whatever ``experiment`` actually held.
    """

    item_identifier: str | None
    """
    The offending item's effective id, or ``None`` when the plan itself holds it.
    """

    @classmethod
    def from_experiment(
        cls, experiment: Any, item_identifier: str | None
    ) -> MalformedExperiment | None:
        """
        :param experiment: The value a manifest gives ``experiment``.
        :param item_identifier: The item holding it, or ``None`` for the plan.
        :return: What is wrong with the value, or ``None`` when it lists its questions.
        """
        problem = cls.most_applicable(experiment=experiment)
        if problem is None:
            return None
        return problem(experiment, item_identifier)

    @classmethod
    def questions_in(cls, experiment: Any) -> list[str]:
        """
        :param experiment: The value a manifest gives ``experiment``, ``None`` when it
            gives none.
        :return: The questions it lists, none when it is missing or malformed.
        """
        if experiment is None or cls.most_applicable(experiment=experiment) is not None:
            return []
        return list(experiment)

    @property
    def item_blocker(self) -> str | None:
        """
        The problem and its correction, on an item's experiment; a plan's own leaves the
        plan out, as :meth:`ValidationProblem.item_blocker` does.
        """
        if self.item_identifier is None:
            return None
        return f"{self.error_message()} - {self.suggest_correction()}"

    @classproperty
    @abstractmethod
    def fault(cls) -> str:
        """
        What is wrong with the value, completing "the experiment ...".
        """

    def error_message(self) -> str:
        owner = (
            "the plan" if self.item_identifier is None else repr(self.item_identifier)
        )
        return f"the experiment of {owner}, {self.value!r}, {self.fault}"


@dataclass
class ExperimentNotAList(MalformedExperiment):
    """
    The value is a single value, such as ``true`` or one bare question.
    """

    @classproperty
    def fault(cls) -> str:
        return "is not a list of questions"

    @classmethod
    def applies(cls, experiment: Any) -> bool:
        return not isinstance(experiment, list)

    def suggest_correction(self) -> str:
        return "write each question the experiment answers as one '- ' entry beneath experiment:"


@dataclass
class ExperimentWithoutQuestions(MalformedExperiment):
    """
    The list is empty.
    """

    @classproperty
    def fault(cls) -> str:
        return "lists no question"

    @classmethod
    def applies(cls, experiment: Any) -> bool:
        return experiment == []

    def suggest_correction(self) -> str:
        return "add the question the experiment answers as a '- ' entry, or remove experiment:"


@dataclass
class ExperimentQuestionNotText(MalformedExperiment):
    """
    An entry is a number, a list or a mapping.
    """

    @classproperty
    def fault(cls) -> str:
        return "holds a question that is not text"

    @classmethod
    def applies(cls, experiment: Any) -> bool:
        return isinstance(experiment, list) and not all(
            isinstance(question, str) for question in experiment
        )

    def suggest_correction(self) -> str:
        return "write every entry beneath experiment: as the text of one question"


@dataclass
class EmptyExperimentQuestion(MalformedExperiment):
    """
    Every entry is text, and one is empty.
    """

    @classproperty
    def fault(cls) -> str:
        return "holds an empty question"

    @classmethod
    def applies(cls, experiment: Any) -> bool:
        return (
            isinstance(experiment, list)
            and all(isinstance(question, str) for question in experiment)
            and not all(experiment)
        )

    def suggest_correction(self) -> str:
        return "write the question beneath experiment: or remove its empty '- ' entry"


@dataclass
class VerdictWithoutExperiment(ValidationProblem):
    """
    An item marked as a verdict depends on no item or plan marked as an experiment.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    def error_message(self) -> str:
        return f"verdict item {self.item_identifier!r} depends_on no experiment - add the experiment item, or {DependencyReferenceSyntax.every_item_of('<plan-id>')} for an experiment plan, to its depends_on"


@dataclass
class MalformedDependencyReference(ValidationProblem):
    """
    An item's ``depends_on`` entry is neither a bare id, ``<plan-id>/<item-id>`` nor
    ``<plan-id>/*``.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    dependency_identifier: str
    """
    The entry, as the manifest wrote it.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} depends_on malformed reference {self.dependency_identifier!r}"


@dataclass
class MissingPlanDirectory(ValidationProblem):
    """
    An item's ``depends_on`` reaches into another plan, with no plans directory given to
    resolve it against.

    Accepting it unchecked would let a reference nothing can resolve count as satisfied,
    which is the fault this form exists to remove.
    """

    item_identifier: str
    """
    The offending item's effective id.
    """

    dependency_identifier: str
    """
    The reference that could not be resolved.
    """

    def error_message(self) -> str:
        return f"item {self.item_identifier!r} depends_on {self.dependency_identifier!r} in another plan, but no plans directory was given to resolve it against"


@dataclass
class UnknownWave(ValidationProblem):
    """
    A track's ``wave`` doesn't resolve to a declared wave.
    """

    track_identifier: str
    """
    The offending track's id.
    """

    wave: Any
    """
    Whatever ``wave`` actually held.
    """

    def error_message(self) -> str:
        return f"track {self.track_identifier!r} has unknown wave {self.wave!r}"


@dataclass
class PlanInAnotherRepository(ValidationProblem):
    """
    The plan is saved from a checkout of a repository other than the one its work is
    for.
    """

    plan_identifier: Any
    """
    The plan's id.
    """

    default_repository: Repository
    """
    The repository the plan's work is for, its ``default_repository``.
    """

    checkout_repository: Repository
    """
    The repository the ``origin`` of the checkout saving the plan names.
    """

    def error_message(self) -> str:
        return (
            f"plan {self.plan_identifier!r} is for {self.default_repository} but was "
            f"to be saved from a checkout of {self.checkout_repository}"
        )

    def suggest_correction(self) -> str:
        """
        Unlike :meth:`ValidationProblem.suggest_correction`, names the checkout to save
        from.
        """
        return f"Save the plan from a checkout of {self.default_repository}."


@dataclass
class OriginNamesNoRepository(ValidationProblem):
    """
    The ``origin`` of the checkout saving the plan names no ``owner/name``, so the
    repository the plan is for cannot be compared against it.
    """

    origin_url: str
    """
    The URL of ``origin``, as configured; empty when the checkout has no ``origin``.
    """

    def error_message(self) -> str:
        return (
            f"this checkout's origin {self.origin_url!r} names no owner/name repository"
        )

    def suggest_correction(self) -> str:
        """
        Unlike :meth:`ValidationProblem.suggest_correction`, names the remote to set.
        """
        return "Set origin to the GitHub URL of the plan's repository."


@dataclass
class DependencyCycle(ValidationProblem):
    """
    A ``depends_on`` chain loops back on itself.

    Undetected, a cycle causes affected items to silently disappear from the rendered
    dependency stack instead of being reported.
    """

    cycle_identifiers: list[str]
    """
    The item ids forming the cycle, in order, with the first id repeated at the end to
    show where it closes.
    """

    def error_message(self) -> str:
        return f"depends_on cycle: {' -> '.join(self.cycle_identifiers)}"


@dataclass
class PlanValidationError(CommandFailure, DataclassException):
    """Raised when a plan.yaml fails schema validation - see plan-schema.md."""

    @classproperty
    def exit_code(cls) -> ManifestToolsExitCode:
        """:return: The status this kind of error ends a command with."""
        return ManifestToolsExitCode.INVALID_MANIFEST

    problems: list[ValidationProblem]
    """
    Every problem found, so a broken manifest is reported in one pass rather than one
    problem at a time.
    """

    def error_message(self) -> str:
        return "; ".join(problem.error_message() for problem in self.problems)

    def suggest_correction(self) -> str:
        return "; ".join(
            correction
            for correction in (
                problem.suggest_correction() for problem in self.problems
            )
            if correction
        )


# %% handing plans over


@dataclass
class PlanOutsideHandoverError(DataclassException, ValueError):
    """
    Raised when a handed-over plan depends on an item of a plan the handover leaves out,
    which the receiver could then never resolve.
    """

    plan_identifier: str
    """
    The handed-over plan holding the dependency.
    """

    missing_plan_identifiers: tuple[str, ...]
    """
    Every plan its items depend on that the handover leaves out.
    """

    def error_message(self) -> str:
        return (
            f"plan {self.plan_identifier!r} depends on items of plans the handover "
            f"leaves out: {', '.join(self.missing_plan_identifiers)}"
        )

    def suggest_correction(self) -> str:
        return (
            "Hand those plans over together with it, or pass "
            f"{PlanHandoverOption.WITHOUT_DEPENDENCIES} to hand it over alone."
        )


@dataclass
class HandoverPlanCycleError(DataclassException, ValueError):
    """
    Raised when handed-over plans depend on each other in a cycle, so no plan can be
    saved before the others it names.
    """

    plan_identifiers: tuple[str, ...]
    """
    The handed-over plans.
    """

    def error_message(self) -> str:
        return (
            "the handed-over plans depend on each other in a cycle: "
            f"{', '.join(self.plan_identifiers)}"
        )

    def suggest_correction(self) -> str:
        return (
            "Move the items that close the cycle into one plan, then hand the plans "
            "over again."
        )


@dataclass
class PlanAlreadyTrackedError(DataclassException, FileExistsError):
    """
    Raised when the receiving notes branch already holds a plan the handover carries.
    """

    plan_identifier: str
    """
    The plan both hold.
    """

    def error_message(self) -> str:
        return f"the notes branch already holds plan {self.plan_identifier!r}"

    def suggest_correction(self) -> str:
        return (
            "Import into a notes branch without that plan, or edit the plan that is "
            "there instead of importing it again."
        )


@dataclass
class HandoverPullRequestNotChosenError(DataclassException, LookupError):
    """
    Raised when the open handover pull requests of a repository do not settle which to
    take over: none is open, the one asked for is not, or several are and neither one
    nor all of them was asked for.
    """

    repository: Repository
    """
    The repository the handover pull requests were looked for on.
    """

    offered: tuple[PullRequestReference, ...]
    """
    Every handover pull request open there.
    """

    requested_number: int | None
    """
    The pull request asked for, ``None`` when none was.
    """

    def error_message(self) -> str:
        offered = "".join(
            f"\n  #{pull_request.number}: {pull_request.url}"
            for pull_request in self.offered
        )
        if not self.offered:
            return f"{self.repository.full_name} has no open handover pull request"
        if self.requested_number is not None:
            return (
                f"#{self.requested_number} is no open handover pull request on "
                f"{self.repository.full_name}; open there:{offered}"
            )
        return (
            f"{self.repository.full_name} has {len(self.offered)} open handover pull "
            f"requests:{offered}"
        )

    def suggest_correction(self) -> str:
        if not self.offered:
            return (
                "Ask the sender to offer the plans to this repository with "
                "'basstler plan-handover offer', or import the directory they sent."
            )
        return (
            f"Take them all over with {PlanHandoverOption.ALL}, or name the one to "
            f"take over with {PlanHandoverOption.PULL_REQUEST}."
        )


@dataclass
class PlanStillNamedError(DataclassException, ValueError):
    """
    Raised when a plan to be removed from the notes branch holds an item that a plan
    staying there still depends on.
    """

    plan_identifier: str
    """
    The plan to be removed.
    """

    named_by: tuple[str, ...]
    """
    Every item staying on the notes branch that depends on one of its items, as ``<plan-
    id>/<item-id>``.
    """

    def error_message(self) -> str:
        return (
            f"plan {self.plan_identifier!r} is still depended on by "
            f"{', '.join(self.named_by)}"
        )

    def suggest_correction(self) -> str:
        return (
            "Drop those dependencies, or remove the plans holding them together with "
            "it."
        )
