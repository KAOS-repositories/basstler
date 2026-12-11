"""
Tests for basstler.recommender.priority_policy: reading the owner's priorities and
refusing a policy that breaks a rule the ranking relies on.
"""

from __future__ import annotations


import pydantic
import pytest

from basstler.github.repository import MalformedRepositoryError, Repository
from basstler.plan.exceptions import UnknownManifestValue
from basstler.plan.model import ManifestKey
from basstler.plan.structure import Plan
from basstler.plan.work_classification import WorkKind
from basstler.recommender.exceptions import (
    IncompleteKindOrder,
    PolicyViolation,
    RepeatedName,
    SharesOverWhole,
    SizeBucketsOutOfOrder,
    SizePointsNotRising,
    EmptyWorkMatcher,
    SizeWithoutBucket,
    UndeclaredFocusArea,
)
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.text_file import TextFile

from basstler_testing.constants.paths import PriorityPolicyFile
from basstler_testing.manifest_builders import manifest_item, minimal_plan


def read_policy(policy_file: PriorityPolicyFile) -> PriorityPolicy:
    """
    :param policy_file: A policy file of the dataset.
    :return: The policy it holds.
    """
    return PriorityPolicy.from_yaml(TextFile(policy_file.value).read())


# %% a valid policy


def test_a_policy_reads_its_kind_order_as_item_kinds():
    """
    The kinds are basstler-plan's, in the order the file lists them.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)

    assert policy.kind_order == (WorkKind.BUG, WorkKind.MAINTENANCE, WorkKind.FEATURE)


def test_a_policy_reads_the_repositories_it_names():
    """
    A topic's and a writing project's ``owner/name`` read as repositories.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)

    assert policy.topics[0].work_matcher.repositories == (
        Repository("owner", "thesis-code"),
    )
    assert policy.writing_projects[0].repository == Repository("owner", "thesis")


def test_a_topic_reads_the_focus_area_it_belongs_to():
    """
    A topic is part of a focus area the policy declares.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)

    assert policy.topics[0].focus_area_name == policy.focus_areas[0].name


def test_a_policy_without_the_optional_sections_sets_none_of_them():
    """
    Focus areas, weekly targets, topics and writing projects may be left out.
    """
    policy = read_policy(PriorityPolicyFile.REQUIRED_SECTIONS)

    assert (
        policy.focus_areas,
        policy.weekly_targets,
        policy.topics,
        policy.writing_projects,
    ) == ((), (), (), ())


@pytest.mark.parametrize(
    "policy_file",
    [PriorityPolicyFile.EVERY_SECTION, PriorityPolicyFile.REQUIRED_SECTIONS],
    ids=str,
)
def test_a_rendered_policy_reads_back_as_the_same_policy(
    policy_file: PriorityPolicyFile,
):
    """
    What :meth:`PriorityPolicy.render` writes is a policy file of its own.
    """
    policy = read_policy(policy_file)

    assert PriorityPolicy.from_yaml(policy.render()) == policy


# %% a policy breaking a rule


@pytest.mark.parametrize(
    ("policy_file", "violation"),
    [
        (PriorityPolicyFile.REPEATED_KIND, IncompleteKindOrder),
        (PriorityPolicyFile.REPEATED_SLOT_SOURCE, RepeatedName),
        (PriorityPolicyFile.SHARES_OVER_WHOLE, SharesOverWhole),
        (PriorityPolicyFile.SIZE_BUCKETS_OUT_OF_ORDER, SizeBucketsOutOfOrder),
        (PriorityPolicyFile.SIZE_POINTS_NOT_RISING, SizePointsNotRising),
        (PriorityPolicyFile.SIZE_WITHOUT_BUCKET, SizeWithoutBucket),
        (PriorityPolicyFile.TOPIC_WITHOUT_MATCH, EmptyWorkMatcher),
        (PriorityPolicyFile.UNDECLARED_FOCUS_AREA, UndeclaredFocusArea),
        (PriorityPolicyFile.TOPIC_IN_UNDECLARED_FOCUS_AREA, UndeclaredFocusArea),
    ],
    ids=str,
)
def test_a_policy_breaking_a_rule_is_refused_for_that_rule(
    policy_file: PriorityPolicyFile, violation: type[PolicyViolation]
):
    """
    Each file breaks one rule, and is refused for it alone.
    """
    with pytest.raises(pydantic.ValidationError) as refused:
        read_policy(policy_file)

    assert [type(error["ctx"]["error"]) for error in refused.value.errors()] == [
        violation
    ]


@pytest.mark.parametrize(
    "policy_file",
    [
        PriorityPolicyFile.UNDECLARED_FOCUS_AREA,
        PriorityPolicyFile.TOPIC_IN_UNDECLARED_FOCUS_AREA,
    ],
    ids=str,
)
def test_an_area_the_policy_does_not_declare_is_named_beside_the_declared_ones(
    policy_file: PriorityPolicyFile,
):
    """
    A weekly target or a topic in an area the policy's ``focus_areas`` leave out: only
    the undeclared one is named.
    """
    with pytest.raises(pydantic.ValidationError) as refused:
        read_policy(policy_file)

    violation = refused.value.errors()[0]["ctx"]["error"]
    assert (violation.focus_area_names, violation.declared_area_names) == (
        ("undeclared",),
        ("declared",),
    )


def test_a_policy_with_a_key_no_section_reads_is_refused():
    """
    A misspelt key is refused, rather than its section left at its default.
    """
    with pytest.raises(pydantic.ValidationError) as refused:
        read_policy(PriorityPolicyFile.UNKNOWN_KEY)

    assert [error["loc"] for error in refused.value.errors()] == [("review_limit",)]


def test_a_policy_naming_a_repository_without_its_owner_is_refused():
    """
    A writing project's repository is read as ``owner/name``.
    """
    with pytest.raises(pydantic.ValidationError) as refused:
        read_policy(PriorityPolicyFile.MALFORMED_REPOSITORY)

    assert isinstance(
        refused.value.errors()[0]["ctx"]["error"], MalformedRepositoryError
    )


# %% a plan's focus against the policy


def test_a_plan_serving_declared_areas_has_no_undeclared_focus():
    """
    A plan and an item each naming an area of the policy's ``focus_areas``.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)
    plan_area, item_area = (area.name for area in policy.focus_areas)
    items = [manifest_item("a", focus=item_area)]
    plan = Plan.from_mapping(minimal_plan(focus=[plan_area], items=items))

    assert policy.undeclared_focus_of(plan) == ()


def test_a_plan_focus_the_policy_does_not_declare_is_reported_once_for_the_plan():
    """
    The item names no focus of its own, so the plan's is not reported for it again.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)
    declared = policy.focus_areas[0].name
    plan = Plan.from_mapping(minimal_plan(focus=[declared, "hobby"]))

    assert policy.undeclared_focus_of(plan) == (
        UnknownManifestValue(ManifestKey.FOCUS, "hobby", None),
    )


def test_an_item_focus_the_policy_does_not_declare_is_reported_for_the_item():
    """
    An item's own focus replaces its plan's, and is checked by itself.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)
    items = [manifest_item("a", focus="hobby")]
    plan = Plan.from_mapping(
        minimal_plan(focus=[policy.focus_areas[0].name], items=items)
    )

    assert policy.undeclared_focus_of(plan) == (
        UnknownManifestValue(ManifestKey.FOCUS, "hobby", "a"),
    )


def test_an_items_inherited_focus_the_policy_does_not_declare_is_reported_for_it():
    """
    Asked of one item, the area it inherits from its plan is reported under its id.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)
    plan = Plan.from_mapping(minimal_plan(focus=["hobby"]))

    assert policy.undeclared_focus_of_item(plan.items[0]) == (
        UnknownManifestValue(ManifestKey.FOCUS, "hobby", plan.items[0].identifier),
    )


# %% the size bucket of a change


@pytest.mark.parametrize(
    ("changed_line_count", "bucket_name"),
    [(0, "S"), (50, "S"), (51, "M"), (200, "M"), (201, "L"), (800, "L"), (801, "XL")],
)
def test_a_change_falls_in_the_first_bucket_its_lines_do_not_exceed(
    changed_line_count, bucket_name
):
    """
    The policy's buckets end at 50, 200 and 800 lines; the last has no end.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)

    assert policy.size_bucket_holding(changed_line_count) == policy.size_bucket_named(
        bucket_name
    )


def test_a_size_estimate_names_the_bucket_of_that_name():
    """
    Each of the policy's buckets is found by its own name.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)

    assert [
        policy.size_bucket_named(bucket.name) for bucket in policy.size_buckets
    ] == list(policy.size_buckets)


@pytest.mark.parametrize("bucket_name", ["XXL", None])
def test_a_size_estimate_naming_no_bucket_finds_none(bucket_name):
    """
    Neither a name the policy lacks nor a missing estimate names a bucket.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)

    assert policy.size_bucket_named(bucket_name) is None
