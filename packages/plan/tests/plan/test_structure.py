"""
Tests for :mod:`basstler.plan.structure`: reading a plan's waves, tracks and items, and
what an item answers about itself.
"""

from __future__ import annotations

import pytest

from basstler.github.repository import Repository
from basstler.github.pull_request_state import (
    LiveState,
)
from basstler.plan.exceptions import MalformedExperiment
from basstler.plan.model import ItemStatus, ManifestKey
from basstler.plan.difficulty import ItemDifficulty
from basstler.plan.model_alias import ModelAlias
from basstler.plan.structure import Item, Plan

from basstler_testing.fixture_plans import experiment_plan_questions
from basstler_testing.manifest_builders import ITEM_SOURCE, manifest_item, minimal_plan

# %% plan items by identifier


def test_plan_indexes_its_items_by_identifier():
    plan = Plan.from_mapping(
        minimal_plan(items=[manifest_item("a"), manifest_item("b")])
    )
    assert plan.items_by_identifier == {item.identifier: item for item in plan.items}


def test_item_from_mapping_accepts_an_item_with_no_branch():
    item_instance = Item.from_mapping(manifest_item("a", branch=None))
    assert item_instance.branch is None
    assert item_instance.identifier == "a"


@pytest.mark.parametrize(
    ("experiment", "own_blockers"),
    [(True, []), ([], ["waits on a review"]), ([3], [])],
)
def test_item_from_mapping_blocks_an_item_on_a_malformed_experiment(
    experiment, own_blockers
):
    """
    An ``experiment`` that lists no questions, such as the former ``true``, reads as a
    blocker after the item's own, and as no questions.
    """
    item_instance = Item.from_mapping(
        manifest_item("a", experiment=experiment, blockers=own_blockers)
    )

    assert item_instance.blockers == [
        *own_blockers,
        MalformedExperiment.from_experiment(experiment, "a").item_blocker,
    ]
    assert item_instance.experiment_questions == []


def test_plan_from_mapping_reads_a_malformed_plan_experiment_as_no_questions():
    plan = Plan.from_mapping(minimal_plan(experiment=True))

    assert plan.experiment_questions == []


@pytest.mark.parametrize("difficulty", list(ItemDifficulty))
def test_item_from_mapping_reads_the_difficulty(difficulty: ItemDifficulty):
    """
    Each of the five levels is read as itself.
    """
    item_instance = Item.from_mapping(manifest_item("a", difficulty=difficulty.value))
    assert item_instance.difficulty is difficulty


@pytest.mark.parametrize("alias", list(ModelAlias))
def test_item_from_mapping_reads_a_recorded_model_as_its_difficulty(alias: ModelAlias):
    """
    An item saved before items had a difficulty reads as the level its model stood for.
    """
    item_instance = Item.from_mapping(
        manifest_item("a", difficulty=None, recommended_model=alias.value)
    )
    assert item_instance.difficulty is ItemDifficulty.from_recommended_model(alias)


def test_item_from_mapping_prefers_the_difficulty_to_a_recorded_model():
    """
    A judged difficulty replaces the reading of the model the item still holds.
    """
    item_instance = Item.from_mapping(
        manifest_item(
            "a",
            difficulty=ItemDifficulty.INTRICATE.value,
            recommended_model=ModelAlias.HAIKU.value,
        )
    )
    assert item_instance.difficulty is ItemDifficulty.INTRICATE


def test_item_from_mapping_has_no_difficulty_unless_the_manifest_names_one():
    """
    Nothing fills in a default for an item that was never judged.
    """
    assert Item.from_mapping(manifest_item("a", difficulty=None)).difficulty is None


# %% Item - precomputed template values


def test_status_and_drift_css_class_without_drift():
    plain_item = Item(
        title="A", branch="a", track="track-1", status=ItemStatus.IN_PROGRESS
    )
    assert plain_item.status_and_drift_css_class == "status-in_progress"


def test_status_and_drift_css_class_with_drift():
    drifted_item = Item(title="A", branch="a", track="track-1", status=ItemStatus.DONE)
    drifted_item.drift_description = "marked done, but pull request #1 is still open"
    assert drifted_item.status_and_drift_css_class == "status-done has-drift"


def test_is_ready_to_unblock_dependents_true_when_done():
    done_item = Item(title="A", branch="a", track="track-1", status=ItemStatus.DONE)
    assert done_item.is_ready_to_unblock_dependents()


def test_is_ready_to_unblock_dependents_true_when_open_and_ready_for_review():
    open_item = Item(
        title="A", branch="a", track="track-1", status=ItemStatus.IN_PROGRESS
    )
    open_item.live_state = LiveState.OPEN_READY
    assert open_item.is_ready_to_unblock_dependents()


def test_is_ready_to_unblock_dependents_false_while_still_a_draft():
    draft_item = Item(
        title="A", branch="a", track="track-1", status=ItemStatus.IN_PROGRESS
    )
    draft_item.live_state = LiveState.OPEN_DRAFT
    assert not draft_item.is_ready_to_unblock_dependents()


def test_is_ready_to_unblock_dependents_false_when_not_started():
    fresh_item = Item(
        title="A", branch="a", track="track-1", status=ItemStatus.NOT_STARTED
    )
    assert not fresh_item.is_ready_to_unblock_dependents()


def test_is_ready_for_dependent_review_true_while_still_a_draft():
    draft_item = Item(
        title="A", branch="a", track="track-1", status=ItemStatus.IN_PROGRESS
    )
    draft_item.live_state = LiveState.OPEN_DRAFT
    assert draft_item.is_ready_for_dependent_review()


def test_is_ready_for_dependent_review_true_when_merged():
    merged_item = Item(
        title="A", branch="a", track="track-1", status=ItemStatus.IN_PROGRESS
    )
    merged_item.live_state = LiveState.MERGED
    assert merged_item.is_ready_for_dependent_review()


def test_is_ready_for_dependent_review_true_when_done_without_a_pull_request():
    done_item = Item(title="A", branch="a", track="track-1", status=ItemStatus.DONE)
    assert done_item.is_ready_for_dependent_review()


def test_is_ready_for_dependent_review_false_when_there_is_no_pull_request():
    fresh_item = Item(
        title="A", branch="a", track="track-1", status=ItemStatus.NOT_STARTED
    )
    assert not fresh_item.is_ready_for_dependent_review()


def test_plan_repository_url():
    plan = Plan(
        id="p",
        title="P",
        description="d",
        default_repository="owner/repo",
        waves=[],
        tracks=[],
        items=[],
    )
    assert plan.repository_url == "https://github.com/owner/repo"


def test_plan_from_mapping_reads_optional_wave_description():
    plan = Plan.from_mapping(
        minimal_plan(
            waves=[
                {
                    ManifestKey.IDENTIFIER.key: "wave-1",
                    ManifestKey.NAME.key: "Wave 1",
                    ManifestKey.DESCRIPTION.key: "why",
                }
            ]
        )
    )
    assert plan.waves[0].description == "why"


def test_plan_from_mapping_defaults_missing_wave_description_to_none():
    plan = Plan.from_mapping(minimal_plan())
    assert plan.waves[0].description is None


def test_plan_from_mapping_ignores_an_unexpected_wave_key_instead_of_crashing():
    plan = Plan.from_mapping(
        minimal_plan(
            waves=[
                {
                    ManifestKey.IDENTIFIER.key: "wave-1",
                    ManifestKey.NAME.key: "Wave 1",
                    "future_field": "unused",
                }
            ]
        )
    )
    assert plan.waves[0].id == "wave-1"


def test_plan_from_mapping_ignores_an_unexpected_track_key_instead_of_crashing():
    plan = Plan.from_mapping(
        minimal_plan(
            tracks=[
                {
                    ManifestKey.IDENTIFIER.key: "track-1",
                    ManifestKey.NAME.key: "Track 1",
                    ManifestKey.WAVE.key: "wave-1",
                    "future_field": "unused",
                }
            ]
        )
    )
    assert plan.tracks[0].id == "track-1"


def test_item_from_mapping_keeps_an_http_session_url():
    plan = Plan.from_mapping(
        minimal_plan(
            items=[manifest_item("a", session="https://claude.ai/code/session/abc")]
        )
    )
    assert plan.items[0].session == "https://claude.ai/code/session/abc"


def test_item_from_mapping_rejects_a_non_http_session_url():
    plan = Plan.from_mapping(
        minimal_plan(items=[manifest_item("a", session="javascript:alert(1)")])
    )
    assert plan.items[0].session is None


def test_item_from_mapping_reads_required_and_optional_fields():
    item_instance = Item.from_mapping(
        manifest_item(
            "a",
            title="Item A",
            status=ItemStatus.IN_PROGRESS.value,
            pull_request_number=7,
            repository="owner/other-repo",
            notes="  some notes  ",
            depends_on=["b"],
            blockers=["waiting on design review"],
        )
    )
    assert item_instance.id == "a"
    assert item_instance.title == "Item A"
    assert item_instance.branch == "a"
    assert item_instance.track == "track-1"
    assert item_instance.status is ItemStatus.IN_PROGRESS
    assert item_instance.pull_request_number == 7
    assert item_instance.repository == "owner/other-repo"
    assert item_instance.notes == "some notes"
    assert item_instance.depends_on == ["b"]
    assert item_instance.blockers == ["waiting on design review"]


def test_item_from_mapping_defaults_every_optional_field_when_omitted():
    item_instance = Item.from_mapping(manifest_item("a", id=None, title="Item A"))
    assert item_instance.id is None
    assert item_instance.pull_request_number is None
    assert item_instance.repository is None
    assert item_instance.session is None
    assert item_instance.notes is None
    assert item_instance.depends_on == []
    assert item_instance.blockers == []
    assert item_instance.sources == []


def test_item_from_mapping_reads_the_sources():
    item_instance = Item.from_mapping(
        manifest_item("a", sources=[ITEM_SOURCE.to_json()])
    )
    assert item_instance.sources == [ITEM_SOURCE]


# %% progress stages


def test_an_item_with_a_pull_request_is_started_whatever_its_status():
    item = Item(title="A", branch="a", track="track-1", status=ItemStatus.NOT_STARTED)
    item.live_state = LiveState.OPEN_DRAFT
    assert item.is_started


@pytest.mark.parametrize(
    "status", [ItemStatus.IN_PROGRESS, ItemStatus.BLOCKED, ItemStatus.DONE]
)
def test_an_item_under_way_is_started_without_a_pull_request(status: ItemStatus):
    assert Item(title="A", branch="a", track="track-1", status=status).is_started


@pytest.mark.parametrize("status", [ItemStatus.NOT_STARTED, ItemStatus.DEFERRED])
def test_an_item_not_under_way_without_a_pull_request_is_not_started(
    status: ItemStatus,
):
    assert not Item(title="A", branch="a", track="track-1", status=status).is_started


@pytest.mark.parametrize("live_state", [LiveState.OPEN_READY, LiveState.MERGED])
def test_an_item_whose_pull_request_left_draft_is_reviewed(live_state: LiveState):
    item = Item(title="A", branch="a", track="track-1", status=ItemStatus.IN_PROGRESS)
    item.live_state = live_state
    assert item.is_reviewed


@pytest.mark.parametrize(
    "live_state",
    [
        LiveState.NO_PULL_REQUEST,
        LiveState.OPEN_DRAFT,
        LiveState.CLOSED_UNMERGED,
        LiveState.NOT_FOUND,
    ],
)
def test_an_item_whose_pull_request_never_left_draft_is_not_reviewed(
    live_state: LiveState,
):
    item = Item(title="A", branch="a", track="track-1", status=ItemStatus.IN_PROGRESS)
    item.live_state = live_state
    assert not item.is_reviewed


# %% experiments and verdicts


def test_plan_from_mapping_reads_the_questions_the_plan_is_an_experiment_on():
    questions = experiment_plan_questions()
    plan = Plan.from_mapping(minimal_plan(**{ManifestKey.EXPERIMENT.key: questions}))
    assert (plan.experiment_questions, plan.is_experiment) == (questions, True)


def test_plan_from_mapping_is_no_experiment_unless_the_manifest_marks_it():
    plan = Plan.from_mapping(minimal_plan())
    assert (plan.experiment_questions, plan.is_experiment) == ([], False)


def test_item_from_mapping_reads_the_questions_the_item_is_an_experiment_on():
    questions = experiment_plan_questions()
    item = Item.from_mapping(manifest_item("a", experiment=questions))
    assert (item.experiment_questions, item.is_experiment) == (questions, True)


def test_item_from_mapping_reads_whether_the_item_is_a_verdict():
    assert Item.from_mapping(manifest_item("a", verdict=True)).is_verdict


def test_item_from_mapping_is_neither_experiment_nor_verdict_unless_marked():
    plain_item = Item.from_mapping(manifest_item("a"))
    assert (plain_item.is_experiment, plain_item.is_verdict) == (False, False)


# %% where an item's pull request lives


def test_an_item_without_its_own_repository_lives_in_the_plan_default():
    plan = plan_holding([item_in_live_state("a", LiveState.NO_PULL_REQUEST)])
    assert plan.repository_of(plan.items[0]) == Repository.parse(
        plan.default_repository
    )


def test_an_item_naming_its_own_repository_lives_there():
    own_item = item_in_live_state("a", LiveState.NO_PULL_REQUEST)
    own_item.repository = "elsewhere/repo"
    plan = plan_holding([own_item])
    assert plan.repository_of(own_item) == Repository.parse(own_item.repository)


# %% a whole plan as a dependency


def plan_holding(items: list[Item], landed_item_count: int = 0) -> Plan:
    """
    :param items: The plan's items.
    :param landed_item_count: How many items landed and were dropped.
    :return: A plan holding exactly those items.
    """
    return Plan(
        id="p",
        title="P",
        description="d",
        default_repository="owner/repo",
        waves=[],
        tracks=[],
        items=items,
        landed_item_count=landed_item_count,
    )


def item_in_live_state(identifier: str, live_state: LiveState) -> Item:
    """
    :param identifier: The item's id.
    :param live_state: Its pull request's live state.
    :return: An in-progress item whose pull request is in *live_state*.
    """
    in_progress_item = Item(
        title=identifier,
        branch=identifier,
        track="track-1",
        status=ItemStatus.IN_PROGRESS,
        id=identifier,
    )
    in_progress_item.live_state = live_state
    return in_progress_item


def test_a_plan_unblocks_its_dependents_once_every_item_does():
    plan = plan_holding(
        [
            item_in_live_state("a", LiveState.MERGED),
            item_in_live_state("b", LiveState.OPEN_READY),
        ]
    )
    assert plan.is_ready_to_unblock_dependents()


def test_a_plan_does_not_unblock_its_dependents_while_one_item_does_not():
    plan = plan_holding(
        [
            item_in_live_state("a", LiveState.OPEN_READY),
            item_in_live_state("b", LiveState.OPEN_DRAFT),
        ]
    )
    assert not plan.is_ready_to_unblock_dependents()


def test_a_plan_whose_every_item_landed_unblocks_its_dependents():
    assert plan_holding([], landed_item_count=2).is_ready_to_unblock_dependents()


def test_a_plan_that_never_held_an_item_does_not_unblock_its_dependents():
    assert not plan_holding([]).is_ready_to_unblock_dependents()


def test_a_plan_is_ready_for_dependent_review_once_every_item_is():
    plan = plan_holding(
        [
            item_in_live_state("a", LiveState.OPEN_DRAFT),
            item_in_live_state("b", LiveState.MERGED),
        ]
    )
    assert plan.is_ready_for_dependent_review()


def test_a_plan_is_not_ready_for_dependent_review_while_one_item_has_no_pull_request():
    plan = plan_holding(
        [
            item_in_live_state("a", LiveState.OPEN_DRAFT),
            item_in_live_state("b", LiveState.NO_PULL_REQUEST),
        ]
    )
    assert not plan.is_ready_for_dependent_review()


# %% deferred work


def test_an_item_is_deferred_when_its_status_says_so():
    deferred_item = item_in_live_state("a", LiveState.NO_PULL_REQUEST)
    deferred_item.status = ItemStatus.DEFERRED
    assert deferred_item.is_deferred


def deferred_item(identifier: str) -> Item:
    """
    :param identifier: The item's id.
    :return: A deferred item with no pull request.
    """
    item = item_in_live_state(identifier, LiveState.NO_PULL_REQUEST)
    item.status = ItemStatus.DEFERRED
    return item


def test_a_plan_whose_every_item_is_deferred_is_deferred():
    plan = plan_holding([deferred_item("a"), deferred_item("b")])
    assert (plan.is_deferred, plan.is_ready_to_unblock_dependents()) == (True, False)


@pytest.mark.parametrize(
    "plan",
    [
        pytest.param(
            plan_holding(
                [deferred_item("a"), item_in_live_state("b", LiveState.MERGED)]
            ),
            id="a deferred item beside a merged one",
        ),
        pytest.param(
            plan_holding([deferred_item("a")], landed_item_count=1),
            id="a deferred item after one landed",
        ),
    ],
)
def test_a_plan_whose_every_item_not_deferred_is_done_unblocks_its_dependents(
    plan: Plan,
):
    assert (plan.is_deferred, plan.is_ready_to_unblock_dependents()) == (False, True)


def test_a_deferred_item_does_not_keep_a_plan_from_dependent_review():
    plan = plan_holding(
        [deferred_item("a"), item_in_live_state("b", LiveState.OPEN_DRAFT)]
    )
    assert plan.is_ready_for_dependent_review()


def test_a_plan_waits_on_its_items_that_are_not_deferred():
    plan = plan_holding(
        [deferred_item("a"), item_in_live_state("b", LiveState.OPEN_DRAFT)]
    )
    assert (plan.is_deferred, plan.is_ready_to_unblock_dependents()) == (False, False)


def test_a_plan_holding_no_deferred_item_is_not_deferred():
    plan = plan_holding([item_in_live_state("a", LiveState.OPEN_DRAFT)])
    assert not plan.is_deferred
