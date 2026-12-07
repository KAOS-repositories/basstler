"""
The repositories the locally served plan site publishes: every one the viewer can read
whose notes hold plans, and the hub's.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from enum import StrEnum
from itertools import chain
from typing import Annotated, Any

from pydantic import AliasPath, Field

from basstler.github.client import GitHubWriter
from basstler.github.graphql import GraphQLRequest, GraphQLResponse
from basstler.github.graphql_listing import AttemptedGraphQLRequest, GraphQLListing
from basstler.github.review_models import PageInfo
from basstler.github.repository import GitHubAddress, Repository
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ProjectLocation
from basstler.plan_site.__main__ import HubSite
from basstler.plan_site.hub import PlanHub
from basstler.plan_site.locations import SiteTemplate
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.shell_configuration import PersonalNotesSetting
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which says which organizations were left out.
"""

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

    repositories: Annotated[list[ListedRepositoryNode | None], Field(alias="nodes")]
    """
    The repositories on this page, ``None`` for one GitHub would not show.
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
class PlanRepositoryDiscovery:
    """
    Finds the repositories the viewer can read whose notes hold plans: their own, those
    they collaborate on, and those of each organization they are a member of that lets
    the viewer's credential list them.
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
        organizations = GraphQLListing(
            TextFile(SiteTemplate.VIEWER_ORGANIZATIONS).read(),
            lambda result: ViewerOrganizationsAnswer.from_json(result).page,
            {ListingVariable.CURSOR: lambda page: page.page_info},
        )
        own = self.repository_listing(
            SiteTemplate.REPOSITORIES_WITH_PLANS,
            lambda result: ViewerRepositoriesAnswer.from_json(result).page,
        )
        # Organizations are listed only once the viewer's own repositories are read.
        pages = chain(
            own.pages(self.execute),
            (
                page
                for organization_page in organizations.pages(self.execute)
                for organization in organization_page.organizations
                for page in self.organization_pages(organization.login)
            ),
        )
        names = [
            node.full_name
            for page in pages
            for node in page.repositories
            if node is not None and node.plans is not None
        ]
        return [Repository.parse(name) for name in dict.fromkeys(names)]

    def execute(self, request: GraphQLRequest) -> dict[str, Any]:
        """
        :return: What GitHub answers *request* with.
        :raises GraphQLErrorsReturned: If GitHub reports errors instead.
        """
        return GraphQLResponse.from_json(self.github.send(request)).result()

    def organization_pages(self, login: str) -> tuple[RepositoryListingPage, ...]:
        """
        :param login: The organization's login.
        :return: Every page of its repositories, none past one GitHub refused, as it
            does an organization restricting the viewer's credential.
        """
        listing = self.repository_listing(
            SiteTemplate.ORGANIZATION_REPOSITORIES_WITH_PLANS,
            lambda result: OrganizationRepositoriesAnswer.from_json(result).page,
            {ListingVariable.ORGANIZATION: login},
        )
        attempt = listing.attempt_pages(
            lambda request: AttemptedGraphQLRequest.send(self.github, request)
        )
        if attempt.refusals:
            refusals = "; ".join(attempt.refusals)
            logger.warning(f"Left out the organization {login}: {refusals}")
        return attempt.pages

    def repository_listing(
        self,
        template: Path,
        read_page: Callable[[dict[str, Any]], RepositoryListingPage],
        variables: Mapping[str, str] | None = None,
    ) -> GraphQLListing[RepositoryListingPage]:
        """
        :return: The listing of the repositories *template* asks for, each with what its
            notes branch holds at the plans directory.
        """
        plans = f"{self.notes_branch}:{ProjectLocation.PLANS.as_posix()}"
        return GraphQLListing(
            TextFile(template).read(),
            read_page,
            {ListingVariable.CURSOR: lambda page: page.page_info},
            {**(variables or {}), ListingVariable.PLANS: plans},
        )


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

    def priority_policy(self) -> PriorityPolicy | None:
        """
        :raises RegistryUnreadableError: If the registry's notes branch cannot be
            fetched.
        :return: The policy the registry's notes hold, ``None`` without a registry or a
            policy.
        """
        if self.registry is None:
            return None
        return HubSite.read_priority_policy(self.registry, self.remote_root)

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
