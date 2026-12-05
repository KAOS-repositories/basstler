"""
Tests for basstler.recommender.priority_policy: reading the owner's priorities and
refusing a policy that breaks a rule the ranking relies on.
"""

from __future__ import annotations

from pathlib import Path

import pydantic
import pytest

from basstler.github.repository import MalformedRepositoryError, Repository
from basstler.plan.work_classification import ItemKind
from basstler.plan_site.exceptions import RegistryUnreadableError
from basstler.recommender.locations import RecommenderProjectLocation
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
from basstler_testing.plan.focus_areas import DECLARED_AREAS, DeclaredArea
from basstler_testing.plan_site.notes_remote import publish_notes

REGISTRY = Repository("owner", "registry")
"""
The repository whose notes hold the policy under test.
"""


def read_policy(policy_file: PriorityPolicyFile) -> PriorityPolicy:
    """
    :param policy_file: A policy file of the dataset.
    :return: The policy it holds, for a playbook declaring the dataset's focus areas.
    """
    return PriorityPolicy.from_yaml(TextFile(policy_file.value).read(), DECLARED_AREAS)


# %% a valid policy


def test_a_policy_reads_its_kind_order_as_item_kinds():
    """
    The kinds are basstler-plan's, in the order the file lists them.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)

    assert policy.kind_order == (ItemKind.BUG, ItemKind.MAINTENANCE, ItemKind.FEATURE)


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
    A topic is part of a focus area the playbook declares.
    """
    policy = read_policy(PriorityPolicyFile.EVERY_SECTION)

    assert policy.topics[0].focus_area_name == DeclaredArea.area_name


def test_a_policy_without_the_optional_sections_sets_none_of_them():
    """
    Weekly targets, topics and writing projects may be left out.
    """
    policy = read_policy(PriorityPolicyFile.REQUIRED_SECTIONS)

    assert (policy.weekly_targets, policy.topics, policy.writing_projects) == (
        (),
        (),
        (),
    )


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

    assert PriorityPolicy.from_yaml(policy.render(), DECLARED_AREAS) == policy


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
def test_an_area_the_playbook_does_not_declare_is_refused(
    policy_file: PriorityPolicyFile,
):
    """
    A weekly target or a topic in an area no item can serve: only the undeclared one is
    named.
    """
    with pytest.raises(UndeclaredFocusArea) as refused:
        read_policy(policy_file)

    assert refused.value.focus_area_names == ("undeclared",)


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


# %% the registry's notes


def test_the_policy_is_read_off_the_registry_notes_branch(tmp_path: Path):
    """
    The policy file sits beside the hub file on the registry's notes branch.
    """
    text = TextFile(PriorityPolicyFile.EVERY_SECTION.value).read()
    publish_notes(
        tmp_path,
        REGISTRY,
        {Path(RecommenderProjectLocation.PRIORITY_POLICY.name): text},
    )

    assert PriorityPolicy.from_registry(REGISTRY, DECLARED_AREAS, str(tmp_path)) == (
        PriorityPolicy.from_yaml(text, DECLARED_AREAS)
    )


def test_a_registry_without_a_policy_reads_as_none(tmp_path: Path):
    """
    A registry whose owner has written no policy yet.
    """
    publish_notes(tmp_path, REGISTRY, {})

    assert PriorityPolicy.from_registry(REGISTRY, DECLARED_AREAS, str(tmp_path)) is None


def test_a_registry_whose_notes_cannot_be_fetched_is_refused(tmp_path: Path):
    """
    A registry with no notes branch fails as the hub file's read does.
    """
    with pytest.raises(RegistryUnreadableError) as refused:
        PriorityPolicy.from_registry(REGISTRY, DECLARED_AREAS, str(tmp_path))

    assert refused.value.registry == REGISTRY
