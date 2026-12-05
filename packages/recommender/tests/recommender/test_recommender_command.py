"""
Tests for basstler.recommender.recommender_command: printing the registry's priority
policy, and the recommender joining a playbook only where the playbook adds it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.github.repository import Repository
from basstler.locations import ProjectLocation
from basstler.playbook.personal_playbook import PersonalPlaybook
from basstler.playbook.contribution import PackageContribution
from basstler.recommender.contribution import RecommenderContribution
from basstler.recommender.exceptions import UndeclaredFocusArea
from basstler.recommender.locations import RecommenderProjectLocation
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.recommender.recommender_command import (
    RecommenderExitCode,
    show_policy,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import PlaybookSnippet, PriorityPolicyFile
from basstler_testing.personal_playbook import PersonalPlaybookClone
from basstler_testing.plan.focus_areas import DECLARED_AREAS
from basstler_testing.plan_site.notes_remote import publish_notes

REGISTRY = Repository("owner", "registry")
"""
The repository whose notes hold the policy under test.
"""

# %% showing the policy


def test_the_policy_is_printed_as_it_renders(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
):
    """
    The output is the policy as :meth:`PriorityPolicy.render` writes it, its focus areas
    checked against the checkout's playbook.
    """
    monkeypatch.chdir(PlaybookSnippet.FOCUS_AREAS)
    text = TextFile(PriorityPolicyFile.EVERY_SECTION.value).read()
    publish_notes(
        tmp_path,
        REGISTRY,
        {Path(RecommenderProjectLocation.PRIORITY_POLICY.name): text},
    )

    status = show_policy(REGISTRY, str(tmp_path))

    assert (status, capsys.readouterr().out.strip()) == (
        RecommenderExitCode.SUCCESS,
        PriorityPolicy.from_yaml(text, DECLARED_AREAS).render().strip(),
    )


def test_a_registry_without_a_policy_fails_for_that(tmp_path: Path):
    """
    A registry whose owner has written no policy yet.
    """
    publish_notes(tmp_path, REGISTRY, {})

    assert show_policy(REGISTRY, str(tmp_path)) == RecommenderExitCode.NO_POLICY


def test_a_checkout_naming_no_registry_fails_for_that(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    Outside any checkout there are no notes to name a registry.
    """
    monkeypatch.chdir(tmp_path)

    assert show_policy() == RecommenderExitCode.NO_REGISTRY


def test_a_policy_naming_an_area_the_checkout_playbook_does_not_declare_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    A checkout without a playbook module declares no focus area at all.
    """
    text = TextFile(PriorityPolicyFile.EVERY_SECTION.value).read()
    publish_notes(
        tmp_path,
        REGISTRY,
        {Path(RecommenderProjectLocation.PRIORITY_POLICY.name): text},
    )
    monkeypatch.chdir(tmp_path)

    with pytest.raises(UndeclaredFocusArea) as refused:
        show_policy(REGISTRY, str(tmp_path))

    policy = PriorityPolicy.from_yaml(text, DECLARED_AREAS)
    assert set(refused.value.focus_area_names) == {
        entry.focus_area_name for entry in (*policy.weekly_targets, *policy.topics)
    }


def test_a_policy_naming_an_area_of_the_approved_personal_playbook_is_printed(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
):
    """
    The owner's areas, declared on their notes branch alone, are areas the policy may
    name.
    """
    clone = PersonalPlaybookClone.create(tmp_path / "clone")
    PersonalPlaybook(clone.root).approve(
        clone.publish(PlaybookSnippet.FOCUS_AREAS / ProjectLocation.PLAYBOOK)
    )
    monkeypatch.chdir(clone.root)
    text = TextFile(PriorityPolicyFile.EVERY_SECTION.value).read()
    publish_notes(
        tmp_path / "remotes",
        REGISTRY,
        {Path(RecommenderProjectLocation.PRIORITY_POLICY.name): text},
    )

    status = show_policy(REGISTRY, str(tmp_path / "remotes"))

    assert (status, capsys.readouterr().out.strip()) == (
        RecommenderExitCode.SUCCESS,
        PriorityPolicy.from_yaml(text, DECLARED_AREAS).render().strip(),
    )


# %% opting in


def test_no_installed_distribution_adds_the_recommender_by_itself():
    """
    Installing basstler-recommender adds nothing to the default playbook.
    """
    assert RecommenderContribution not in (
        PackageContribution.installed_package_contributions()
    )
