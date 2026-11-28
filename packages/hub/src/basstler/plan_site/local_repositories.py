"""
The repositories the locally served plan site publishes: every one the viewer can read
whose notes hold plans, and the hub's.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from enum import StrEnum
from itertools import chain
from typing import Annotated, Any

from pydantic import AliasPath, Field

from basstler.github.client import GitHubWriter
from basstler.github.graphql import GraphQLRequest, GraphQLResponse
from basstler.github.repository import GitHubAddress, Repository
from basstler.github.review_models import PageInfo
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ProjectLocation
from basstler.plan_site.hub import PlanHub
from basstler.plan_site.locations import SiteTemplate
from basstler.shell_configuration import PersonalNotesSetting
from basstler.text_file import TextFile

# %% the listings


class ListingVariable(StrEnum):
    """
    The variables the listing queries in :class:`SiteTemplate` declare.
    """

    CURSOR = "cursor"
    PLANS = "plans"
    ORGANIZATION = "organization"


class ListedPage(ValidatedJSONModel):
    """
    One page of a paged listing.
    """

    page_info: Annotated[PageInfo, Field(alias="pageInfo")]
    """
    Whether another page follows, and the cursor to request it with.
    """


class ListedRepositoryNode(ValidatedJSONModel):
    """
    One repository of a listing.
    """

    full_name: Annotated[str, Field(alias="nameWithOwner")]
    """
    The repository, as ``owner/name``.
    """

    plans: dict[str, Any] | None
    """
    What its notes branch holds at the plans directory, ``None`` when nothing.
    """


class RepositoryListingPage(ListedPage):
    """
    One page of repositories.
    """

    repositories: Annotated[list[ListedRepositoryNode], Field(alias="nodes")]
    """
    The repositories on this page.
    """


class ListedOrganizationNode(ValidatedJSONModel):
    """
    One organization the viewer is a member of.
    """

    login: str
    """
    The organization's login, which names it on GitHub.
    """


class OrganizationListingPage(ListedPage):
    """
    One page of the organizations the viewer is a member of.
    """

    organizations: Annotated[list[ListedOrganizationNode], Field(alias="nodes")]
    """
    The organizations on this page.
    """


class ViewerRepositoriesAnswer(ValidatedJSONModel):
    """
    What :attr:`SiteTemplate.REPOSITORIES_WITH_PLANS` answers.
    """

    page: Annotated[
        RepositoryListingPage,
        Field(validation_alias=AliasPath("viewer", "repositories")),
    ]
    """
    The page asked for.
    """


class OrganizationRepositoriesAnswer(ValidatedJSONModel):
    """
    What :attr:`SiteTemplate.ORGANIZATION_REPOSITORIES_WITH_PLANS` answers.
    """

    page: Annotated[
        RepositoryListingPage,
        Field(validation_alias=AliasPath("organization", "repositories")),
    ]
    """
    The page asked for.
    """


class ViewerOrganizationsAnswer(ValidatedJSONModel):
    """
    What :attr:`SiteTemplate.VIEWER_ORGANIZATIONS` answers.
    """

    page: Annotated[
        OrganizationListingPage,
        Field(validation_alias=AliasPath("viewer", "organizations")),
    ]
    """
    The page asked for.
    """


@dataclass(frozen=True)
class ListingQuery[Page: ListedPage]:
    """
    A GraphQL query that lists something one page at a time.
    """

    template: Path
    """
    The file holding the query.
    """

    read_page: Callable[[Any], Page]
    """
    Reads the page out of what the query answers.
    """

    variables: Mapping[str, str] = field(default_factory=dict)
    """
    The query's variables other than the cursor.
    """


@dataclass(frozen=True)
class PlanRepositoryDiscovery:
    """
    Finds the repositories the viewer can read whose notes hold plans: their own, those
    they collaborate on, and those of each organization they are a member of.
    """

    github: GitHubWriter
    """
    What sends the GraphQL queries, as the viewer.
    """

    notes_branch: str
    """
    The branch repositories keep their notes on.
    """

    def repositories(self) -> list[Repository]:
        """
        :return: Each repository with plans on :attr:`notes_branch`, once each, the
            viewer's own first.
        """
        organizations = ListingQuery(
            SiteTemplate.VIEWER_ORGANIZATIONS,
            lambda result: ViewerOrganizationsAnswer.from_json(result).page,
        )
        # Organizations are listed only once the viewer's own repositories are read.
        listings = chain(
            [
                self.repository_listing(
                    SiteTemplate.REPOSITORIES_WITH_PLANS,
                    lambda result: ViewerRepositoriesAnswer.from_json(result).page,
                )
            ],
            (
                self.repository_listing(
                    SiteTemplate.ORGANIZATION_REPOSITORIES_WITH_PLANS,
                    lambda result: (
                        OrganizationRepositoriesAnswer.from_json(result).page
                    ),
                    {ListingVariable.ORGANIZATION: organization.login},
                )
                for page in self.pages(organizations)
                for organization in page.organizations
            ),
        )
        names = [
            node.full_name
            for listing in listings
            for page in self.pages(listing)
            for node in page.repositories
            if node.plans is not None
        ]
        return [Repository.parse(name) for name in dict.fromkeys(names)]

    def repository_listing(
        self,
        template: Path,
        read_page: Callable[[Any], RepositoryListingPage],
        variables: Mapping[str, str] | None = None,
    ) -> ListingQuery[RepositoryListingPage]:
        """
        :return: The listing of the repositories *template* asks for, each with what its
            notes branch holds at the plans directory.
        """
        plans = f"{self.notes_branch}:{ProjectLocation.PLANS.as_posix()}"
        return ListingQuery(
            template, read_page, {**(variables or {}), ListingVariable.PLANS: plans}
        )

    def pages[Page: ListedPage](self, listing: ListingQuery[Page]) -> Iterator[Page]:
        """
        :return: Every page *listing* answers, first page first.
        """
        query = TextFile(listing.template).read()
        cursor = None
        while True:
            request = GraphQLRequest(
                query=query,
                variables={**listing.variables, ListingVariable.CURSOR: cursor},
            )
            answer = GraphQLResponse.from_json(self.github.send(request))
            page = listing.read_page(answer.result())
            yield page
            if not page.page_info.has_next_page:
                return
            cursor = page.page_info.end_cursor


# %% the selection


@dataclass(frozen=True)
class RepositorySelection:
    """
    Which repositories the locally served site publishes.
    """

    registry: Repository | None = None
    """
    The repository whose notes hold the hub file, ``None`` when there is no hub.
    """

    narrowed_to: tuple[Repository, ...] = ()
    """
    The only repositories to publish, every one when empty.
    """

    remote_root: str = GitHubAddress.WEB.value
    """
    Where repositories are fetched from, as :meth:`Repository.clone_url_under` takes it.
    """

    def hub(self, github: GitHubWriter, site_url: str) -> PlanHub:
        """
        :param github: What lists the viewer's repositories.
        :param site_url: The address the site is served from.
        :return: A hub file publishing the selected repositories on that address.
        """
        registry_hub = (
            PlanHub.from_registry(self.registry, self.remote_root)
            if self.registry is not None
            else None
        )
        notes_branch = (
            registry_hub.notes_branch
            if registry_hub is not None
            else PersonalNotesSetting.BRANCH.default
        )
        listed = [str(repository) for repository in self.narrowed_to]
        if not listed:
            discovery = PlanRepositoryDiscovery(github, notes_branch)
            listed = [str(repository) for repository in discovery.repositories()]
            listed += registry_hub.repositories if registry_hub is not None else []
        return PlanHub(
            registry=str(self.registry) if self.registry is not None else None,
            repositories=list(dict.fromkeys(listed)),
            site_url=site_url,
            notes_branch=notes_branch,
        )
