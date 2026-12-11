"""
Tests for :mod:`basstler.plan.validation`: every schema rule a plan.yaml must satisfy.
"""

from __future__ import annotations

from typing import Any

import pytest
import yaml

from basstler.plan.exceptions import (
    DependencyCycle,
    DuplicateItemId,
    InvalidBlockers,
    InvalidDependsOn,
    InvalidExternalDependencies,
    InvalidLandedItemCount,
    InvalidManifestRoot,
    InvalidSchemaVersion,
    InvalidSources,
    EmptyExperimentQuestion,
    ExperimentNotAList,
    ExperimentQuestionNotText,
    ExperimentWithoutQuestions,
    ItemDependsOnOwnPlan,
    MalformedDependencyReference,
    MalformedExperiment,
    MissingPlanDirectory,
    MissingDifficulty,
    PlanInAnotherRepository,
    PlanValidationError,
    SelfPlanReference,
    SharedBranch,
    UnknownDependency,
    UnknownDependencyPlan,
    UnknownManifestValue,
    UnknownRecommendedModel,
    UnknownStatus,
    UnknownTrack,
    UnknownWave,
    VerdictWithoutExperiment,
)
from basstler.github.repository import Repository
from basstler.plan.difficulty import ItemDifficulty
from basstler.plan.dependencies import (
    DependencyReference,
    PlanDirectory,
)
from basstler.plan.model import (
    ExternalDependency,
    ItemStatus,
    ManifestKey,
    PlanDocument,
    PlanManifest,
)
from basstler.plan.model_alias import ModelAlias
from basstler.plan.validation import PlanValidator
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.fixture_plans import (
    PLAN_UNDER_TEST_ID,
    FixturePlanId,
    ForeignItemId,
    experiment_plan_questions,
    fixture_item,
    fixture_manifest,
    foreign_reference,
    whole_plan_reference,
)
from basstler_testing.manifest_builders import ITEM_SOURCE, manifest_item, minimal_plan

# %% plan validation


def test_validation_accepts_a_well_formed_manifest():
    PlanValidator(minimal_plan()).validate()  # must not raise


def test_validation_rejects_wrong_schema_version():
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(schema_version=2)).validate()
    assert isinstance(error.value.problems[0], InvalidSchemaVersion)
    assert error.value.problems[0].actual_value == 2


@pytest.mark.parametrize("landed_item_count", [-1, "two", True, 1.5])
def test_validation_rejects_a_landed_item_count_that_is_not_a_whole_number(
    landed_item_count,
):
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(landed_item_count=landed_item_count)).validate()
    assert error.value.problems == [InvalidLandedItemCount(landed_item_count)]


def test_validation_accepts_a_landed_item_count():
    PlanValidator(minimal_plan(landed_item_count=2)).validate()  # must not raise


def test_validation_rejects_duplicate_item_ids():
    items = [
        manifest_item("a"),
        manifest_item("a", title="A again", branch="a2"),
    ]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    duplicate_problems = [
        p for p in error.value.problems if isinstance(p, DuplicateItemId)
    ]
    assert duplicate_problems == [DuplicateItemId(["a"])]


def test_validation_rejects_unknown_track():
    items = [manifest_item("a", track="no-such-track")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert any(isinstance(problem, UnknownTrack) for problem in error.value.problems)


def test_validation_rejects_unknown_wave():
    tracks = [
        {
            ManifestKey.IDENTIFIER.key: "track-1",
            ManifestKey.NAME.key: "Track 1",
            ManifestKey.WAVE.key: "no-such-wave",
        }
    ]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(tracks=tracks)).validate()
    assert any(isinstance(problem, UnknownWave) for problem in error.value.problems)


def test_validation_rejects_unknown_depends_on():
    items = [manifest_item("a", depends_on=["ghost"])]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert any(
        isinstance(problem, UnknownDependency) for problem in error.value.problems
    )


def test_validation_rejects_depends_on_that_is_not_a_list():
    # A plain string is iterable char-by-char - must be rejected outright,
    # not silently misinterpreted as a list of one-character dependencies.
    items = [manifest_item("a", depends_on="b")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert any(
        isinstance(problem, InvalidDependsOn) for problem in error.value.problems
    )


def test_validation_rejects_blockers_that_is_not_a_list():
    # A plain string is iterable char-by-char - must be rejected outright,
    # not silently misinterpreted as one blocker per character.
    items = [manifest_item("a", blockers="some prose describing the blocker")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert any(isinstance(problem, InvalidBlockers) for problem in error.value.problems)


def test_validation_rejects_external_dependencies_that_is_not_a_list():
    items = [manifest_item("a", external_dependencies="other-plan/some-item")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert any(
        isinstance(problem, InvalidExternalDependencies)
        for problem in error.value.problems
    )


def test_validation_rejects_an_external_dependency_that_is_not_a_record():
    items = [manifest_item("a", external_dependencies=["other-plan/some-item"])]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert any(
        isinstance(problem, InvalidExternalDependencies)
        for problem in error.value.problems
    )


def test_validation_accepts_external_dependencies_that_resolve_to_nothing():
    record = ExternalDependency(
        reference="other-plan/some-item",
        title="Some item",
        status=ItemStatus.IN_PROGRESS,
        plan_description="What the other plan is for.",
    )
    items = [manifest_item("a", external_dependencies=[record.content])]

    PlanValidator(minimal_plan(items=items)).validate()


# %% sources


UNREADABLE_SOURCES: dict[str, Any] = yaml.safe_load(
    TextFile(DatasetLocation.UNREADABLE_ITEM_SOURCES).read()
)
"""
Entries of an item's ``sources`` that are no CSL item of a web page, by what is wrong
with each.
"""


def test_validation_accepts_an_item_with_sources():
    items = [manifest_item("a", sources=[ITEM_SOURCE.to_json()])]

    assert PlanValidator(minimal_plan(items=items)).problems == []


def test_validation_rejects_sources_that_is_not_a_list():
    source = ITEM_SOURCE.to_json()
    items = [manifest_item("a", sources=source)]

    assert PlanValidator(minimal_plan(items=items)).problems == [
        InvalidSources("a", source)
    ]


@pytest.mark.parametrize(
    "entry", list(UNREADABLE_SOURCES.values()), ids=list(UNREADABLE_SOURCES)
)
def test_validation_rejects_a_source_that_is_no_csl_item_of_a_web_page(entry: Any):
    items = [manifest_item("a", sources=[ITEM_SOURCE.to_json(), entry])]

    assert PlanValidator(minimal_plan(items=items)).problems == [
        InvalidSources("a", entry)
    ]


def test_validation_rejects_unknown_status():
    items = [manifest_item("a", status="in-review")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert any(isinstance(problem, UnknownStatus) for problem in error.value.problems)


def test_validation_rejects_a_recommended_model_that_is_no_alias():
    items = [manifest_item("a", recommended_model="claude-opus-5")]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert any(
        isinstance(problem, UnknownRecommendedModel) for problem in error.value.problems
    )


def test_validation_rejects_a_difficulty_that_is_no_level():
    """
    A difficulty outside the five levels is a problem on any item, new or saved.
    """
    items = [manifest_item("a", difficulty="hard")]
    validator = PlanValidator(minimal_plan(items=items))
    assert validator.problems == [
        UnknownManifestValue(ManifestKey.DIFFICULTY, "hard", item_identifier="a")
    ]


def test_validation_accepts_an_item_with_no_difficulty():
    """
    Without the saved plan to compare with, no item is known to be new.
    """
    items = [manifest_item("a", difficulty=None)]
    PlanValidator(minimal_plan(items=items)).validate()


def test_a_save_requires_a_difficulty_on_an_item_the_saved_plan_lacks():
    """
    Only the item the saved plan lacks is refused; the one it holds may stay unjudged.
    """
    items = [
        manifest_item("old", difficulty=None),
        manifest_item("new", difficulty=None),
    ]
    validator = PlanValidator(
        minimal_plan(items=items), saved_item_identifiers=frozenset({"old"})
    )
    assert validator.problems == [MissingDifficulty(item_identifier="new")]


def test_a_save_of_a_plan_not_saved_before_requires_a_difficulty_on_every_item():
    """
    Every item of a plan saved for the first time is new.
    """
    items = [
        manifest_item("a", difficulty=None),
        manifest_item("b", difficulty=None),
    ]
    validator = PlanValidator(
        minimal_plan(items=items), saved_item_identifiers=frozenset()
    )
    assert validator.problems == [
        MissingDifficulty(item_identifier="a"),
        MissingDifficulty(item_identifier="b"),
    ]


@pytest.mark.parametrize("recommended_model", list(ModelAlias))
def test_a_save_accepts_a_new_item_that_records_a_model_in_place_of_a_difficulty(
    recommended_model,
):
    """
    A plan written before items had a difficulty, such as a handed-over one, still
    saves.
    """
    items = [
        manifest_item("new", difficulty=None, recommended_model=recommended_model.value)
    ]
    PlanValidator(
        minimal_plan(items=items), saved_item_identifiers=frozenset()
    ).validate()


@pytest.mark.parametrize("difficulty", list(ItemDifficulty))
def test_a_save_accepts_a_new_item_of_every_difficulty(difficulty):
    """
    Each of the five levels satisfies the check on a new item.
    """
    items = [manifest_item("new", difficulty=difficulty.value)]
    PlanValidator(
        minimal_plan(items=items), saved_item_identifiers=frozenset()
    ).validate()


@pytest.mark.parametrize("recommended_model", list(ModelAlias))
def test_validation_accepts_every_alias_an_item_recorded_before(recommended_model):
    """
    Every model an old item may hold is still a valid value.
    """
    items = [
        manifest_item("a", difficulty=None, recommended_model=recommended_model.value)
    ]
    PlanValidator(minimal_plan(items=items)).validate()


@pytest.mark.parametrize("status", ["in_progress", ItemStatus.IN_PROGRESS.value])
def test_validation_accepts_a_status_in_either_spelling(status):
    """
    ``in_progress`` is the spelling manifests were written in before the values took
    spaces, and stays readable beside the current one.
    """
    items = [
        {
            "id": "a",
            "title": "A",
            "branch": "a",
            "track": "track-1",
            "status": status,
            "recommended_model": ModelAlias.SONNET.value,
        }
    ]
    PlanValidator(minimal_plan(items=items)).validate()


def test_validation_collects_every_problem_not_just_the_first():
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(schema_version=2, tracks=[])).validate()
    problem_types = {type(problem) for problem in error.value.problems}
    assert InvalidSchemaVersion in problem_types
    assert UnknownTrack in problem_types


def test_plan_validation_error_message_joins_every_problem_description():
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(schema_version=2)).validate()
    assert str(error.value) == "schema_version must be 1, got 2"


def test_validation_rejects_an_empty_manifest_instead_of_crashing():
    # yaml.safe_load returns None for an empty file - PlanValidator must
    # report this as a PlanValidationError, not crash with an AttributeError
    # from calling .get() on None.
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(None).validate()
    assert isinstance(error.value.problems[0], InvalidManifestRoot)
    assert error.value.problems[0].actual_value is None


def test_validation_rejects_a_non_mapping_manifest_instead_of_crashing():
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(["not", "a", "mapping"]).validate()
    assert isinstance(error.value.problems[0], InvalidManifestRoot)


def test_problems_of_a_well_formed_manifest_is_empty():
    assert PlanValidator(minimal_plan()).problems == []


def test_problems_lists_what_validate_raises():
    validator = PlanValidator(minimal_plan(schema_version=2, tracks=[]))
    with pytest.raises(PlanValidationError) as error:
        validator.validate()
    assert validator.problems == error.value.problems


def test_problems_of_a_non_mapping_manifest_is_its_invalid_root():
    assert PlanValidator(None).problems == [InvalidManifestRoot(None)]


def test_validation_rejects_a_same_track_dependency_cycle():
    # A same-track cycle (a depends on b, b depends on a) must not pass
    # validation - without this check the cycle silently drops both items
    # (and anything depending on them) out of the rendered track later, with
    # no indication data was lost.
    items = [
        manifest_item("a", depends_on=["b"]),
        manifest_item("b", depends_on=["a"]),
    ]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert error.value.problems == [DependencyCycle(["a", "b", "a"])]


def test_validation_rejects_an_item_depending_on_itself():
    items = [manifest_item("a", depends_on=["a"])]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert error.value.problems == [DependencyCycle(["a", "a"])]


def test_validation_reports_a_cycle_from_its_earliest_listed_item():
    # The walk may enter the cycle anywhere; the report starts where the
    # manifest does, so it reads the same however the search ran.
    items = [
        manifest_item("a", depends_on=["c"]),
        manifest_item("b", depends_on=["a"]),
        manifest_item("c", depends_on=["b"]),
    ]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(minimal_plan(items=items)).validate()
    assert error.value.problems == [DependencyCycle(["a", "c", "b", "a"])]


def test_validation_accepts_a_dependency_chain_without_a_cycle():
    items = [
        manifest_item("a"),
        manifest_item("b", depends_on=["a"]),
        manifest_item("c", depends_on=["a", "b"]),
    ]
    PlanValidator(minimal_plan(items=items)).validate()  # must not raise


# %% cross-plan references - validation


def plan_depending_on(dependency_text: str) -> dict[str, Any]:
    """
    A one-item manifest whose single item depends on *dependency_text*.

    :param dependency_text: The one entry of that item's ``depends_on``.
    """
    return minimal_plan(
        items=[
            manifest_item("a", depends_on=[dependency_text]),
        ]
    )


def test_validation_accepts_a_reference_into_another_plan():
    PlanValidator(
        plan_depending_on(foreign_reference(ForeignItemId.READY)),
        PlanDirectory(DatasetLocation.PLANS),
    ).validate()


def test_validation_rejects_an_unknown_plan():
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            plan_depending_on(
                foreign_reference(ForeignItemId.READY, FixturePlanId.ABSENT)
            ),
            PlanDirectory(DatasetLocation.PLANS),
        ).validate()
    assert error.value.problems == [
        UnknownDependencyPlan(
            "a", foreign_reference(ForeignItemId.READY, FixturePlanId.ABSENT)
        )
    ]


def test_validation_rejects_an_unknown_item_in_a_known_plan():
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            plan_depending_on(foreign_reference(ForeignItemId.ABSENT)),
            PlanDirectory(DatasetLocation.PLANS),
        ).validate()
    assert error.value.problems == [
        UnknownDependency("a", foreign_reference(ForeignItemId.ABSENT))
    ]


def test_validation_rejects_a_reference_to_the_plans_own_id():
    # One item, one spelling: the bare id already names it, so the qualified
    # form would be a second way to write the same edge. Two items, so the
    # rejected spelling is the only thing wrong with the manifest - an item
    # qualifying its own id would also be a self-dependency.
    own_reference = foreign_reference("a", PLAN_UNDER_TEST_ID)
    plan = minimal_plan(
        items=[
            manifest_item("a"),
            manifest_item("b", depends_on=[own_reference]),
        ]
    )
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(plan, PlanDirectory(DatasetLocation.PLANS)).validate()
    assert error.value.problems == [SelfPlanReference("b", own_reference)]


def test_validation_rejects_a_malformed_reference():
    malformed = DependencyReference.separator.join(
        [FixturePlanId.OTHER, ManifestKey.WAVE.key, ForeignItemId.READY]
    )
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            plan_depending_on(malformed),
            PlanDirectory(DatasetLocation.PLANS),
        ).validate()
    assert error.value.problems == [MalformedDependencyReference("a", malformed)]


def test_validation_rejects_a_cross_plan_reference_with_no_plans_directory():
    # Passing it unchecked is the silent-ready fault this feature exists to
    # remove, so an unresolvable reference is refused instead.
    reference = foreign_reference(ForeignItemId.READY)
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(plan_depending_on(reference)).validate()
    assert error.value.problems == [MissingPlanDirectory("a", reference)]


def test_validation_rejects_a_cycle_that_runs_through_another_plan():
    # other-plan's foreign-depending-back depends on test-plan/a, so this
    # closes a loop that neither manifest can see on its own.
    reference = foreign_reference(ForeignItemId.DEPENDING_BACK)
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            plan_depending_on(reference),
            PlanDirectory(DatasetLocation.PLANS),
        ).validate()
    assert error.value.problems == [DependencyCycle(["a", reference, "a"])]


# %% a whole plan as a dependency


def test_validation_accepts_a_reference_to_every_item_of_another_plan():
    PlanValidator(
        plan_depending_on(whole_plan_reference()),
        PlanDirectory(DatasetLocation.PLANS),
    ).validate()


def test_validation_rejects_every_item_of_an_unknown_plan():
    reference = whole_plan_reference(FixturePlanId.ABSENT)
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            plan_depending_on(reference), PlanDirectory(DatasetLocation.PLANS)
        ).validate()
    assert error.value.problems == [UnknownDependencyPlan("a", reference)]


def test_validation_rejects_an_item_depending_on_its_own_plan():
    reference = whole_plan_reference(PLAN_UNDER_TEST_ID)
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            plan_depending_on(reference), PlanDirectory(DatasetLocation.PLANS)
        ).validate()
    assert error.value.problems == [ItemDependsOnOwnPlan("a", reference)]


def test_validation_rejects_a_whole_plan_reference_with_no_plans_directory():
    reference = whole_plan_reference()
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(plan_depending_on(reference)).validate()
    assert error.value.problems == [MissingPlanDirectory("a", reference)]


def test_validation_rejects_a_cycle_that_runs_through_a_whole_plan():
    """
    Other-plan's foreign-depending-back depends on test-plan/a, so depending on all of
    other-plan closes a loop through that one item.
    """
    reference = whole_plan_reference(FixturePlanId.OTHER)
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            plan_depending_on(reference), PlanDirectory(DatasetLocation.PLANS)
        ).validate()
    assert error.value.problems == [
        DependencyCycle(
            ["a", reference, foreign_reference(ForeignItemId.DEPENDING_BACK), "a"]
        )
    ]


# %% experiments and verdicts


def test_validation_accepts_a_verdict_on_an_experiment_item_of_its_own_plan():
    plan = minimal_plan(
        items=[
            manifest_item("trial", experiment=experiment_plan_questions()),
            manifest_item("decision", verdict=True, depends_on=["trial"]),
        ]
    )
    PlanValidator(plan).validate()


@pytest.mark.parametrize(
    "experiment_reference",
    [
        whole_plan_reference(),
        foreign_reference(ForeignItemId.TRIAL_DONE, FixturePlanId.EXPERIMENT),
    ],
)
def test_validation_accepts_a_verdict_on_an_experiment_in_another_plan(
    experiment_reference: str,
):
    plan = minimal_plan(
        items=[
            manifest_item("a", verdict=True, depends_on=[experiment_reference]),
        ]
    )
    PlanValidator(plan, PlanDirectory(DatasetLocation.PLANS)).validate()


@pytest.mark.parametrize(
    "items",
    [
        [manifest_item("a", verdict=True)],
        [
            manifest_item("trial"),
            manifest_item("a", verdict=True, depends_on=["trial"]),
        ],
        [
            manifest_item(
                "a",
                verdict=True,
                depends_on=[
                    foreign_reference(
                        ForeignItemId.TRIAL_NOT_STARTED, FixturePlanId.EXPERIMENT
                    )
                ],
            )
        ],
    ],
    ids=[
        "no dependency",
        "an unmarked item of its own plan",
        "an unmarked item of an experiment plan",
    ],
)
def test_validation_rejects_a_verdict_depending_on_no_experiment(
    items: list[dict[str, Any]],
):
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            minimal_plan(items=items), PlanDirectory(DatasetLocation.PLANS)
        ).validate()
    assert error.value.problems == [VerdictWithoutExperiment("a")]


def test_validation_rejects_a_verdict_depending_on_a_plan_that_is_no_experiment(
    tmp_path,
):
    unmarked = fixture_manifest(FixturePlanId.EXPERIMENT)
    del unmarked[ManifestKey.EXPERIMENT.key]
    manifest_path = tmp_path / FixturePlanId.EXPERIMENT / PlanDocument.MANIFEST
    manifest_path.parent.mkdir()
    PlanManifest(unmarked).write(manifest_path)
    plan = minimal_plan(
        items=[manifest_item("a", verdict=True, depends_on=[whole_plan_reference()])]
    )
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(plan, PlanDirectory(tmp_path)).validate()
    assert error.value.problems == [VerdictWithoutExperiment("a")]


def test_validation_rejects_an_item_verdict_mark_that_is_no_boolean():
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            minimal_plan(items=[manifest_item("a", verdict="yes")])
        ).validate()
    assert error.value.problems == [
        UnknownManifestValue(ManifestKey.VERDICT, "yes", "a")
    ]


MALFORMED_EXPERIMENTS = [
    pytest.param(True, ExperimentNotAList, id="a boolean"),
    pytest.param("Does it work?", ExperimentNotAList, id="a bare question"),
    pytest.param([], ExperimentWithoutQuestions, id="an empty list"),
    pytest.param([""], EmptyExperimentQuestion, id="an empty question"),
    pytest.param([1], ExperimentQuestionNotText, id="a question that is no text"),
    pytest.param([1, ""], ExperimentQuestionNotText, id="no text and an empty one"),
]
"""
Each ``experiment`` value that lists no questions, beside the problem it is reported as.
"""


@pytest.mark.parametrize(("experiment", "problem"), MALFORMED_EXPERIMENTS)
def test_validation_names_what_is_wrong_with_an_item_experiment(
    experiment: Any, problem: type[MalformedExperiment]
):
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            minimal_plan(items=[manifest_item("a", experiment=experiment)])
        ).validate()
    assert error.value.problems == [problem(experiment, "a")]


@pytest.mark.parametrize(("experiment", "problem"), MALFORMED_EXPERIMENTS)
def test_validation_names_what_is_wrong_with_a_plan_experiment(
    experiment: Any, problem: type[MalformedExperiment]
):
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            minimal_plan(**{ManifestKey.EXPERIMENT.key: experiment})
        ).validate()
    assert error.value.problems == [problem(experiment, None)]


def test_an_experiment_listing_its_questions_has_no_problem():
    assert MalformedExperiment.from_experiment(experiment_plan_questions(), "a") is None


def test_a_validation_error_suggests_how_to_fix_each_of_its_problems():
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            minimal_plan(
                items=[
                    manifest_item("a", experiment=True),
                    manifest_item("b", experiment=[]),
                ]
            )
        ).validate()
    assert error.value.suggest_correction() == "; ".join(
        problem.suggest_correction() for problem in error.value.problems
    )


# %% the repository whose checkout saves the plan


def test_validation_rejects_a_plan_saved_from_another_repositorys_checkout():
    """
    A plan is saved only from a checkout of the repository its work is for.
    """
    plan = minimal_plan()
    checkout_repository = Repository("another-owner", "another-repository")
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(plan, checkout_repository=checkout_repository).validate()
    assert error.value.problems == [
        PlanInAnotherRepository(
            PLAN_UNDER_TEST_ID,
            Repository.parse(plan[ManifestKey.DEFAULT_REPOSITORY.key]),
            checkout_repository,
        )
    ]


def test_validation_accepts_a_plan_saved_from_its_own_repository_in_any_letter_case():
    """
    GitHub resolves a repository's name in any letter case.
    """
    plan = minimal_plan()
    checkout_repository = Repository.parse(
        plan[ManifestKey.DEFAULT_REPOSITORY.key].upper()
    )
    PlanValidator(plan, checkout_repository=checkout_repository).validate()


# %% one item per branch


def test_validation_rejects_two_items_of_one_plan_naming_one_branch():
    items = [
        manifest_item("a", branch="shared"),
        manifest_item("b", branch="shared"),
    ]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            minimal_plan(items=items), PlanDirectory(DatasetLocation.PLANS)
        ).validate()
    assert error.value.problems == [SharedBranch("shared", ["a", "b"])]


def test_validation_rejects_a_branch_an_item_of_another_plan_names():
    foreign_item = fixture_item(FixturePlanId.OTHER, ForeignItemId.NOT_STARTED)
    branch = foreign_item[ManifestKey.BRANCH.key]
    items = [manifest_item("a", branch=branch)]
    with pytest.raises(PlanValidationError) as error:
        PlanValidator(
            minimal_plan(items=items), PlanDirectory(DatasetLocation.PLANS)
        ).validate()
    assert error.value.problems == [
        SharedBranch(branch, ["a", foreign_reference(ForeignItemId.NOT_STARTED)])
    ]


def test_validation_accepts_a_branch_the_saved_copy_of_the_same_plan_names(tmp_path):
    """
    A save validates against the notes branch, which still holds the plan as it was.
    """
    plan = minimal_plan()
    saved_copy = tmp_path / PLAN_UNDER_TEST_ID / PlanDocument.MANIFEST
    saved_copy.parent.mkdir()
    saved_copy.write_text(yaml.safe_dump(plan), encoding="utf-8")
    PlanValidator(plan, PlanDirectory(tmp_path)).validate()


def test_a_sibling_plan_that_is_no_mapping_does_not_stop_the_branch_check(tmp_path):
    sibling = tmp_path / FixturePlanId.ABSENT / PlanDocument.MANIFEST
    sibling.parent.mkdir()
    sibling.write_text("- not a plan\n", encoding="utf-8")

    PlanValidator(minimal_plan(), PlanDirectory(tmp_path)).validate()
