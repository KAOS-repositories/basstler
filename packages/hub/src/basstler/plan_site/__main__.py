#!/usr/bin/env python3
"""
Build the plan site: the hub, each repository's plans, and each plan's page.

Reads the hub file, fetches every repository it lists, and renders that repository's
plans with the live state of every pull request they reference. Nothing here needs a
Claude session or belongs to an account, so the site is the same for everyone:

    <site>/                          the hub, one card per repository
    <site>/<owner>/<repo>/           that repository's plans
    <site>/<owner>/<repo>/<plan>/    a plan's page

Usage:
    python3 -m basstler.plan_site --registry <owner/repo> --output _site \\
        [--site-url <url>] [--remote-root <url or directory>]

The hub file is read off the registry's notes branch. A plan whose manifest fails
validation, or a repository whose notes cannot be fetched, is reported and left out;
everything else is still published.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

import yaml

from basstler.class_property import classproperty

from basstler.github.pull_request_source import (
    GitHubPullRequestSource,
    PullRequestSource,
)
from basstler.github.repository import GitHubAddress, Repository
from basstler.locations import ProjectLocation
from basstler.plan.dependencies import DependencyResolver, PlanDirectory
from basstler.plan.goal import Goal
from basstler.plan.goal_path import GoalPath, NeededItems
from basstler.plan.other_repository_plans import OtherRepositoryPlans
from basstler.plan_site.goal_page import GoalPage, GoalSummary
from basstler.plan.exceptions import PlanValidationError
from basstler.plan.model import PlanDocument
from basstler.plan.repository_rules import RepositoryRules
from basstler.plan.structure import Plan
from basstler.plan.validation import PlanValidator
from basstler.plan.validation_configuration import ValidationConfiguration
from basstler.playbook.playbook import DefaultPlaybook
from basstler.plan_site.cards import PlanTimeAttribute
from basstler.plan_site.exceptions import PlansCheckoutFailedError
from basstler.plan_site.hub import NotesBranch, PlanHub, SiteAddress
from basstler.plan_site.hub_page import (
    CountedItem,
    HubPage,
    PlanSummary,
    ProgressCard,
    RepositoryIndexPage,
    RepositorySummary,
    SiteStylesheet,
    SiteSummary,
    SkippedPage,
)
from basstler.plan_site.item_classifier import ItemClassifier
from basstler.plan_site.plan_page import PlanPage, RenderedPlanPage
from basstler.plan_site.plan_page_header import PlanPageHeader
from basstler.plan_site.publication_scope import (
    PublicationScope,
    PublicRepositoriesOnly,
)
from basstler.regular_expression import (
    CharacterSet,
    MarkupElement,
    RegularExpression,
)
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""


class SiteFile(StrEnum):
    """
    The files the site writes beside its pages.
    """

    PAGE = "index.html"
    """
    The page a directory serves, for the hub, every index and every plan alike.
    """

    NO_JEKYLL = ".nojekyll"
    """
    The marker that stops GitHub Pages from running Jekyll over already-rendered HTML.
    """

    DIGEST = "site-digest.txt"
    """
    The site's :class:`SiteDigest`, which a deploy compares with the published one.
    """

    STYLESHEET = "site.css"
    """
    The one stylesheet every page links, at the site's root.
    """


@dataclass(frozen=True)
class SiteDigest:
    """
    A fingerprint of a built site's pages: two builds have the same digest exactly when
    they publish the same files with the same content, apart from the build time.
    """

    site_directory: Path
    """
    The root directory the site was built into.
    """

    @classproperty
    def build_time_pattern(cls) -> re.Pattern[bytes]:
        """
        The element a plan page shows the build time in.

        >>> pattern = SiteDigest.build_time_pattern
        >>> pattern.search(b'<p><time data-refreshed-at="1">12:00</time></p>')[0]
        b'<time data-refreshed-at="1">12:00</time>'
        """
        any_other_attributes = CharacterSet.any_except(">").zero_or_more()
        return MarkupElement(
            "time",
            CharacterSet.any_except("<").zero_or_more(),
            attributes=RegularExpression.sequence(
                any_other_attributes, PlanTimeAttribute.REFRESHED, any_other_attributes
            ),
        ).compiled_for_bytes()

    @property
    def value(self) -> str:
        """
        The fingerprint, as a hexadecimal SHA-256, leaving out :attr:`SiteFile.DIGEST`.
        """
        digest = hashlib.sha256()
        for path in sorted(self.site_directory.rglob("*")):
            relative_path = path.relative_to(self.site_directory)
            if not path.is_file() or relative_path == Path(SiteFile.DIGEST):
                continue
            digest.update(relative_path.as_posix().encode())
            digest.update(hashlib.sha256(self.content_of(path)).digest())
        return digest.hexdigest()

    @staticmethod
    def content_of(path: Path) -> bytes:
        """
        :param path: A built file.
        :return: Its content without the build time, so a build that changed nothing
            else has the published digest and skips the deploy.
        """
        return SiteDigest.build_time_pattern.sub(b"", path.read_bytes())

    def write(self) -> None:
        """
        Write :attr:`value` to the site's :attr:`SiteFile.DIGEST`.
        """
        TextFile(self.site_directory / SiteFile.DIGEST).write(f"{self.value}\n")


# %% a plan as the notes branch stores it


@dataclass
class PlanSource:
    """
    One plan's manifest and roadmap, as read from its directory on the notes branch.
    """

    directory_name: str
    """
    The plan's directory name, which is also the path its page is published under.
    """

    manifest: dict[str, Any]
    """
    The parsed ``plan.yaml``, not yet validated.
    """

    roadmap_text: str
    """
    The plan's ``roadmap.md``, or an empty string if it has none.
    """

    @classmethod
    def from_directory(cls, directory: Path) -> PlanSource:
        """
        Read one plan's directory.

        :param directory: The directory holding the plan's manifest.
        :return: The plan's source.
        """
        roadmap = directory / PlanDocument.ROADMAP
        return cls(
            directory_name=directory.name,
            manifest=yaml.safe_load(TextFile(directory / PlanDocument.MANIFEST).read()),
            roadmap_text=TextFile(roadmap).read() if roadmap.exists() else "",
        )

    @classmethod
    def every_plan_in(cls, plans_directory: Path) -> list[PlanSource]:
        """
        Read every plan under a ``plans`` directory, in directory-name order.

        :param plans_directory: The directory holding one subdirectory per plan.
        :return: Each subdirectory that carries a manifest.
        """
        return [
            cls.from_directory(manifest.parent)
            for manifest in sorted(plans_directory.glob(f"*/{PlanDocument.MANIFEST}"))
        ]


# %% the site


@dataclass
class PublishedPlan:
    """
    One plan rendered to its page, with the entry the index lists it under.
    """

    page: RenderedPlanPage
    """
    The plan's rendered page.
    """

    summary: PlanSummary
    """
    The plan's card on its repository's index.
    """


@dataclass
class SiteSection[SectionCard: ProgressCard](ABC):
    """
    One part of the site: the pages it writes under the site's root, and the card that
    stands for it on the page above: a repository's on the hub, or the whole site's.
    """

    address: SiteAddress
    """
    The address the whole site is served from, which every link is built on.
    """

    pull_request_source: PullRequestSource
    """
    Where the live pull request state comes from.
    """

    built_at: datetime = field(default_factory=lambda: datetime.now(UTC), kw_only=True)
    """
    When the site is built, which every plan page shows as its last refresh.
    """

    @property
    def stylesheet_url(self) -> str:
        """
        The address of the site's one stylesheet, which every page links.
        """
        return f"{self.address.hub_url}{SiteFile.STYLESHEET}"

    @abstractmethod
    def build(self, output: Path) -> SectionCard:
        """
        Render this part of the site.

        :param output: The site's root directory.
        :return: The card summing this part up.
        """

    @staticmethod
    def write_page(directory: Path, html: str) -> None:
        """
        :param directory: The directory the page is served from.
        :param html: The page's rendered HTML.
        """
        directory.mkdir(parents=True, exist_ok=True)
        TextFile(directory / SiteFile.PAGE).write(html)


@dataclass
class RepositorySite(SiteSection[RepositorySummary]):
    """
    One repository's plans: their pages plus the index linking them.
    """

    notes: NotesBranch
    """
    The repository's notes branch, which holds and dates its plans.
    """

    plans_directory: Path = field(init=False)
    """
    The notes branch's ``plans`` directory, checked out with one subdirectory per plan.
    """

    plan_directory: PlanDirectory = field(init=False)
    """
    The same plans, as the ``<plan-id>/<item-id>`` entries of any one of them resolve
    against.
    """

    repository_rules: RepositoryRules = field(init=False)
    """
    The rules every plan of the repository follows, as its notes branch holds them.
    """

    def __post_init__(self) -> None:
        """
        Check the plans out of the notes branch and load them and the repository's rules.
        """
        self.plans_directory = self.notes.check_out_plans()
        self.plan_directory = PlanDirectory(
            self.plans_directory, repository=str(self.notes.repository)
        )
        self.repository_rules = RepositoryRules.from_file(
            self.plans_directory / ProjectLocation.PLAN_RULES.name
        )

    def plan_url(self, directory_name: str) -> str:
        """
        :param directory_name: The plan's directory name.
        :return: The address its page is served from.
        """
        return self.address.plan_url(self.notes.repository, directory_name)

    def build(self, output: Path) -> RepositorySummary:
        """
        Render this repository's index and plans into the site.

        :param output: The site's root directory.
        :return: The repository's card on the hub, naming every plan left out.
        """
        sources = PlanSource.every_plan_in(self.plans_directory)
        skipped = {
            source.directory_name: page
            for source in sources
            if (page := self.skipped_page_of(source)) is not None
        }
        published = {
            source.directory_name: self.publish(source)
            for source in sources
            if source.directory_name not in skipped
        }
        repository_directory = output / str(self.notes.repository)
        for directory_name, plan in published.items():
            self.write_page(repository_directory / directory_name, plan.page.html)
        goals: list[GoalSummary] = []
        skipped_goals: list[SkippedPage] = []
        for goal in Goal.every_goal_in(self.plans_directory):
            needed = NeededItems.of_goal(goal, self.plan_directory)
            if needed.unresolved:
                skipped_goals.append(self.skipped_goal_page_of(needed))
                continue
            goals.append(self.publish_goal(needed, repository_directory))
        repository = RepositorySummary.over_plans(
            str(self.notes.repository),
            self.address.repository_url(self.notes.repository),
            [plan.summary for plan in published.values()],
            list(skipped.values()) + skipped_goals,
        )
        index = RepositoryIndexPage(
            repository,
            self.address.hub_url,
            self.stylesheet_url,
            goals,
            api_root=self.address.api_root,
        )
        self.write_page(repository_directory, index.render())
        return repository

    def skipped_goal_page_of(self, needed: NeededItems) -> SkippedPage:
        """
        :param needed: A goal's items, some of whose references name no item.
        :return: Why the goal is left out of the site, logging it.
        """
        page = SkippedPage(
            site_path=self.goal_site_path(needed.goal),
            reason="; ".join(problem.error_message() for problem in needed.unresolved),
        )
        logger.warning(f"{page.site_path} is not published: {page.reason}")
        return page

    def goal_site_path(self, goal: Goal) -> str:
        """
        :param goal: One of the repository's goals.
        :return: Where its page is published below the site's address.
        """
        return (
            f"{self.notes.repository}/{ProjectLocation.PLAN_GOALS.name}/"
            f"{goal.identifier}"
        )

    def publish_goal(
        self, needed: NeededItems, repository_directory: Path
    ) -> GoalSummary:
        """
        Render one goal's page into the site.

        :param needed: The goal's items, every reference among them resolved.
        :param repository_directory: The directory the repository's pages are served from.
        :return: The goal's entry on the repository's index.
        """
        path = GoalPath.from_needed_items(needed, self.pull_request_source)
        page = GoalPage(
            path=path,
            repository_name=str(self.notes.repository),
            stylesheet_url=self.stylesheet_url,
            hub_url=self.address.hub_url,
            index_url=self.address.repository_url(self.notes.repository),
            locate_item_card=lambda reference: self.address.item_url(
                (
                    Repository.parse(reference.notes_repository)
                    if reference.notes_repository is not None
                    else self.notes.repository
                ),
                reference.plan_id,
                reference.item_identifier,
            ),
            built_at=self.built_at,
            api_root=self.address.api_root,
        )
        self.write_page(
            repository_directory
            / ProjectLocation.PLAN_GOALS.name
            / path.goal.identifier,
            page.render(),
        )
        return GoalSummary.from_path(
            path, self.address.goal_url(self.notes.repository, path.goal.identifier)
        )

    def skipped_page_of(self, source: PlanSource) -> SkippedPage | None:
        """
        :param source: The plan to check.
        :return: Why it is left out of the site, logging it, or ``None`` when its
            manifest passes validation.
        """
        problems = PlanValidator(
            source.manifest,
            self.plan_directory,
            configuration=ValidationConfiguration.from_playbook(DefaultPlaybook()),
        ).problems
        if not problems:
            return None
        page = SkippedPage(
            site_path=f"{self.notes.repository}/{source.directory_name}",
            reason=PlanValidationError(problems).error_message(),
        )
        logger.warning(f"{page.site_path} is not published: {page.reason}")
        return page

    def publish(self, source: PlanSource) -> PublishedPlan:
        """
        Render one valid plan.

        :param source: The plan to render.
        :return: Its page and its index entry.
        """
        plan = Plan.from_mapping(source.manifest)
        dependencies = DependencyResolver(plan, self.plan_directory)
        live_pull_requests = self.pull_request_source.live_pull_requests_of(
            dependencies.pull_request_references
        )
        for repository, failure in live_pull_requests.read_failures.items():
            logger.warning(
                f"{self.notes.repository}/{source.directory_name}: "
                f"{ItemClassifier.access_warning_of(repository, failure)}"
            )
        renderer = PlanPage(
            stylesheet_url=self.stylesheet_url,
            api_root=self.address.api_root,
            plan=plan,
            roadmap_text=source.roadmap_text,
            repository_rules=self.repository_rules,
            live_pull_requests=live_pull_requests,
            header=PlanPageHeader(
                tracking_url=self.tracking_url_of(plan),
                hub_url=self.address.hub_url,
                index_url=self.address.repository_url(self.notes.repository),
                history=self.notes.history_of(source.directory_name),
                built_at=self.built_at,
            ),
            plan_directory=self.plan_directory,
            locate_plan_page=self.plan_url,
        )
        page = renderer.render()
        summary = PlanSummary(
            id=plan.id,
            title=plan.title,
            description=plan.description,
            page_url=self.plan_url(source.directory_name),
            counted_items=CountedItem.from_plan(plan),
        )
        return PublishedPlan(page=page, summary=summary)

    def tracking_url_of(self, plan: Plan) -> str | None:
        """
        :param plan: The plan whose tracking issue to link.
        :return: The tracking issue's page, or ``None`` if the plan has none.
        """
        if plan.tracking_issue is None:
            return None
        return self.pull_request_source.issue_url(
            Repository.parse(plan.default_repository), plan.tracking_issue
        )


@dataclass
class HubSite(SiteSection[SiteSummary]):
    """
    The whole site: the hub page over every repository the hub file lists.
    """

    hub: PlanHub
    """
    The hub file, naming the repositories to publish.
    """

    publication_scope: PublicationScope
    """
    Which of the listed repositories the site may publish.
    """

    remote_root: str = GitHubAddress.WEB.value
    """
    Where the listed repositories are fetched from, as
    :meth:`Repository.clone_url_under` takes it.
    """

    def build(self, output: Path) -> SiteSummary:
        """
        Render every repository, then the hub linking them and the stylesheet every page
        links, then the site's digest.

        :param output: The directory to write the site into.
        :return: The site's summary, holding every repository's card in the hub file's
            order.
        """
        with tempfile.TemporaryDirectory() as scratch:
            sites = [
                self.site_of(
                    Repository.parse(repository), Path(scratch) / str(position)
                )
                for position, repository in enumerate(self.hub.repositories)
            ]
            self.share_plans(
                [site for site in sites if isinstance(site, RepositorySite)],
                Path(scratch) / "other-repositories",
            )
            repositories = [
                site.build(output) if isinstance(site, RepositorySite) else site
                for site in sites
            ]
        summary = SiteSummary.over_repositories(repositories)
        self.write_page(
            output,
            HubPage(
                summary, self.stylesheet_url, api_root=self.address.api_root
            ).render(),
        )
        TextFile(output / SiteFile.STYLESHEET).write(SiteStylesheet().render())
        (output / SiteFile.NO_JEKYLL).touch()
        SiteDigest(output).write()
        return summary

    def share_plans(self, sites: list[RepositorySite], scratch: Path) -> None:
        """
        Let each repository's goals name items of every other repository's plans: those
        the hub lists as fetched for the site, any other read the first time a goal
        names it.

        :param sites: The repositories whose notes were fetched.
        :param scratch: An empty directory to fetch the other repositories' notes into.
        """
        others = OtherRepositoryPlans(scratch, self.hub.notes_branch, self.remote_root)
        for site in sites:
            site.plan_directory.other_repositories.update(
                {
                    str(other.notes.repository): other.plan_directory
                    for other in sites
                    if other is not site
                }
            )
            others.reading(site.plan_directory)

    def site_of(
        self, repository: Repository, scratch: Path
    ) -> RepositorySite | RepositorySummary:
        """
        :param repository: The repository to publish.
        :param scratch: A directory of its own to fetch the notes into.
        :return: The repository's site, its plans checked out, or its card left out
            when the site may not publish it or its notes or plans cannot be read.
        """
        if (exclusion := self.publication_scope.exclusion_of(repository)) is not None:
            logger.warning(f"{repository} is not published: {exclusion}")
            return RepositorySummary.left_out(str(repository), exclusion)
        notes = NotesBranch.fetch(
            repository, self.hub.notes_branch, self.remote_root, scratch
        )
        if notes is None:
            return RepositorySummary.left_out(
                str(repository), f"cannot fetch {self.hub.notes_branch}"
            )
        try:
            return RepositorySite(
                address=self.address,
                pull_request_source=self.pull_request_source,
                notes=notes,
                built_at=self.built_at,
            )
        except PlansCheckoutFailedError as failure:
            logger.warning(failure.error_message())
            return RepositorySummary.left_out(
                str(repository), f"cannot check out its plans: {failure.error_output}"
            )


def main() -> int:
    """
    Parse arguments and build the site. See the module docstring for the CLI contract.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--registry", required=True, help="The repository whose notes hold the hub file"
    )
    parser.add_argument(
        "--output", required=True, type=Path, help="The directory to write the site to"
    )
    parser.add_argument(
        "--site-url", default=None, help="The site's address, if not the hub file's"
    )
    parser.add_argument(
        "--remote-root",
        default=GitHubAddress.WEB.value,
        help="Where repositories are fetched from, as <root>/<owner>/<repo>.git",
    )
    arguments = parser.parse_args()

    hub = PlanHub.from_registry(
        Repository.parse(arguments.registry), arguments.remote_root
    )
    if hub is None:
        logger.error(f"{arguments.registry} has no hub file on its notes branch.")
        return 1
    site_url = arguments.site_url or hub.site_url
    if not site_url:
        logger.error("The hub file names no site_url; pass --site-url.")
        return 1
    site = HubSite(
        address=SiteAddress(site_url),
        pull_request_source=GitHubPullRequestSource.from_environment(
            reads_mergeable_states=True
        ),
        hub=hub,
        publication_scope=PublicRepositoriesOnly(),
        remote_root=arguments.remote_root,
    )
    summary = site.build(arguments.output)
    logger.info(f"published {summary.progress_label} to {arguments.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
