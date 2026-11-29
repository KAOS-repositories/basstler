"""
Tests for choosing the repositories the locally served plan site publishes.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from basstler.github.client import GitHubResponse, GitHubWrite, GitHubWriter
from basstler.github.repository import Repository
from basstler.plan_site.hub import PlanHub
from basstler.plan_site.local_repositories import (
    PlanRepositoryDiscovery,
    RepositorySelection,
)
from basstler.shell_configuration import PersonalNotesSetting

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.constants.site import SiteRepository, SiteSampleText
from .test_hub import publish_notes
from basstler.locations import ProjectLocation
from basstler.plan_site.locations import SiteProjectLocation
from basstler.text_file import TextFile

PRIVATE_NOTES = Repository("owner", "private-notes")
TEAM_NOTES = Repository("an-organization", "team-notes")

# %% GitHub answering the repository listing


@dataclass
class PagedAnswers(GitHubWriter):
    """
    Answers each write with the next recorded response.
    """

    answers: Iterator[dict[str, Any]]
    """
    The responses, first first.
    """

    writes: list[GitHubWrite] = field(default_factory=list)
    """
    Every write sent.
    """

    def attempt_send(self, write: GitHubWrite) -> GitHubResponse:
        self.writes.append(write)
        return GitHubResponse(next(self.answers))


@pytest.fixture
def github() -> PagedAnswers:
    """
    :return: A viewer whose own repositories come in two pages, and who is a member of
        one organization with one page of repositories.
    """
    return PagedAnswers(
        iter(
            [
                json.loads(TextFile(path).read())
                for path in (
                    DatasetLocation.REPOSITORIES_WITH_PLANS_FIRST_PAGE,
                    DatasetLocation.REPOSITORIES_WITH_PLANS_LAST_PAGE,
                    DatasetLocation.VIEWER_ORGANIZATIONS,
                    DatasetLocation.ORGANIZATION_REPOSITORIES,
                )
            ]
        )
    )


def test_discovery_finds_every_repository_whose_notes_hold_plans(github: PagedAnswers):
    """
    Only the repositories whose notes branch holds a plans directory are found, the
    viewer's own across pages and then each organization's.
    """
    discovery = PlanRepositoryDiscovery(github, PersonalNotesSetting.BRANCH.default)

    assert discovery.repositories() == [
        SiteRepository.NOTES.value,
        PRIVATE_NOTES,
        TEAM_NOTES,
    ]


def test_discovery_asks_for_the_next_page_by_its_cursor(github: PagedAnswers):
    """
    Each page after the first is asked for with the cursor the previous page ended at.
    """
    PlanRepositoryDiscovery(github, PersonalNotesSetting.BRANCH.default).repositories()

    first, second, *_ = [write.to_json()["variables"] for write in github.writes]
    assert (first["cursor"], second["cursor"]) == (None, "second-page")
    assert first["plans"] == (
        f"{PersonalNotesSetting.BRANCH.default}:{ProjectLocation.PLANS.as_posix()}"
    )


def test_discovery_lists_each_organizations_repositories_by_its_login(
    github: PagedAnswers,
):
    """
    Each organization the viewer is a member of is listed by its own login, so a
    member's view of every other organization's forks is never listed.
    """
    PlanRepositoryDiscovery(github, PersonalNotesSetting.BRANCH.default).repositories()

    organization_repositories = github.writes[-1].to_json()["variables"]
    assert organization_repositories["organization"] == TEAM_NOTES.owner


def test_an_organization_refusing_the_viewers_credential_is_left_out():
    """
    An organization GitHub will not list for the viewer's credential leaves out only its
    own repositories, not the whole site.
    """
    github = PagedAnswers(
        iter(
            [
                json.loads(TextFile(path).read())
                for path in (
                    DatasetLocation.REPOSITORIES_WITH_PLANS_FIRST_PAGE,
                    DatasetLocation.REPOSITORIES_WITH_PLANS_LAST_PAGE,
                    DatasetLocation.VIEWER_ORGANIZATIONS,
                    DatasetLocation.ORGANIZATION_REFUSED,
                )
            ]
        )
    )

    discovery = PlanRepositoryDiscovery(github, PersonalNotesSetting.BRANCH.default)

    assert discovery.repositories() == [SiteRepository.NOTES.value, PRIVATE_NOTES]


# %% the selection


@pytest.fixture
def registry_remotes(tmp_path: Path) -> Path:
    """
    :return: A directory standing in for GitHub, whose registry's hub file lists the
        registry and a repository the viewer's listing does not hold.
    """
    remote_root = tmp_path / "remotes"
    hub = PlanHub(
        registry=str(SiteRepository.NOTES.value),
        repositories=[
            str(SiteRepository.NOTES.value),
            str(SiteRepository.MISSING.value),
        ],
        site_url=SiteSampleText.SITE_URL.value,
    )
    publish_notes(
        remote_root,
        SiteRepository.NOTES.value,
        {
            SiteProjectLocation.PLAN_HUB.relative_to(
                ProjectLocation.PLANS
            ): hub.to_text()
        },
    )
    return remote_root


def test_the_selection_is_the_discovered_repositories_and_the_hubs(
    github: PagedAnswers, registry_remotes: Path
):
    """
    The site shows every discovered repository and every one the registry's hub lists,
    each once.
    """
    selection = RepositorySelection(
        registry=SiteRepository.NOTES.value, remote_root=str(registry_remotes)
    )

    hub = selection.hub(github, SiteSampleText.SITE_URL.value)

    assert hub.repositories == [
        str(SiteRepository.NOTES.value),
        str(PRIVATE_NOTES),
        str(TEAM_NOTES),
        str(SiteRepository.MISSING.value),
    ]
    assert hub.site_url == SiteSampleText.SITE_URL.value


def test_without_a_registry_the_selection_is_what_is_discovered(github: PagedAnswers):
    """
    With no registry, the site shows the discovered repositories alone.
    """
    hub = RepositorySelection().hub(github, SiteSampleText.SITE_URL.value)

    assert hub.repositories == [
        str(SiteRepository.NOTES.value),
        str(PRIVATE_NOTES),
        str(TEAM_NOTES),
    ]


def test_naming_repositories_narrows_the_site_to_them_without_listing_any():
    """
    Named repositories are the whole site, and the viewer's repositories are never
    listed.
    """
    github = PagedAnswers(iter([]))

    hub = RepositorySelection(narrowed_to=(PRIVATE_NOTES,)).hub(
        github, SiteSampleText.SITE_URL.value
    )

    assert (hub.repositories, github.writes) == ([str(PRIVATE_NOTES)], [])
