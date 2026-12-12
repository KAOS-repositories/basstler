#!/usr/bin/env python3
"""
Build the plan site from the registry's hub file: the hub, each repository's plans with
their pull requests' live state, and what to work on next ranked by the registry's
priority policy, if any. What cannot be read is reported and left out. It writes::

    <site>/                          the hub, one card per repository
    <site>/<owner>/<repo>/           that repository's plans
    <site>/<owner>/<repo>/<plan>/    a plan's page
    <site>/recommendations.json      the ranking the hub shows

Usage::

    python3 -m basstler.plan_site --registry <owner/repo> --output _site \\
        [--site-url <url>] [--remote-root <url or directory>] [--response-store <file>]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from abc import ABC, abstractmethod
import dataclasses
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from basstler.class_property import classproperty

from basstler.github.account import GitHubAccount
from basstler.github.client import GitHubRestClient, ResponseStore
from basstler.github.pull_request_source import (
    GitHubPullRequestSource,
    PullRequestSource,
)
from basstler.github.repository import GitHubAddress, Repository
from basstler.locations import PathEnumeration, ProjectLocation
from basstler.plan.dependencies import DependencyResolver, PlanDirectory
from basstler.plan.exceptions import PlanValidationError
from basstler.plan.model import PlanDocument
from basstler.plan.model_scale import ModelScale, ModelScaleSetting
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
from basstler.plan_site.recommendations import (
    Recommendations,
    RankingPanel,
    TaskEntryPoint,
)
from basstler.recommender.locations import RecommenderProjectLocation
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.recommender.task_source import RepositoryWork
from basstler.recommender.work_ranker import WorkRanker
from basstler.recommender.work_task import IssueTask, PlanItemTask, WorkTask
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

DIGESTED_BUILD_TIME = datetime.min.replace(tzinfo=UTC)
"""
The build time every ranking is digested with, so builds at different times compare
equal; any fixed time serves.
"""


class SiteFile(PathEnumeration):
    """
    The files the site writes beside its pages.
    """

    PAGE = Path("index.html")
    """
    The page a directory serves, for the hub, every index and every plan alike.
    """

    NO_JEKYLL = Path(".nojekyll")
    """
    The marker that stops GitHub Pages from running Jekyll over already-rendered HTML.
    """

    DIGEST = Path("site-digest.txt")
    """
    The site's :class:`SiteDigest`, which a deploy compares with the published one.
    """

    STYLESHEET = Path("site.css")
    """
    The one stylesheet every page links, at the site's root.
    """

    RECOMMENDATIONS = Path("recommendations.json")
    """
    The ranking of what to work on next, as the hub reads it.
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
            if not path.is_file() or relative_path == SiteFile.DIGEST:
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
        content = SiteDigest.build_time_pattern.sub(b"", path.read_bytes())
        if path.name != SiteFile.RECOMMENDATIONS.name:
            return content
        ranking = Recommendations.from_json(json.loads(content))
        undated = dataclasses.replace(ranking, built_at=DIGESTED_BUILD_TIME)
        return json.dumps(undated.to_json()).encode()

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

    dependencies: DependencyResolver
    """
    The plan with its dependencies resolved, every item holding the live state the
    page shows.
    """

    directory_name: str
    """
    The plan's directory on the notes branch, which its page is published under.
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

    model_scale: ModelScale = field(init=False)
    """
    The scale the notes' owner picked for the models their plan items are recommended on.
    """

    published_plans: dict[str, PublishedPlan] = field(init=False, default_factory=dict)
    """
    Each plan :meth:`build` rendered, by its id.
    """

    def __post_init__(self) -> None:
        """
        Check the plans out of the notes branch and load them, the repository's rules
        and the owner's model scale.
        """
        self.plans_directory = self.notes.check_out_plans()
        self.plan_directory = PlanDirectory(self.plans_directory)
        self.repository_rules = RepositoryRules.from_file(
            self.plans_directory / ProjectLocation.PLAN_RULES.name
        )
        self.model_scale = ModelScaleSetting.from_file(
            self.plans_directory / ProjectLocation.MODEL_SCALE.name
        ).scale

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
        self.published_plans = {
            plan.dependencies.plan.id: plan for plan in published.values()
        }
        repository_directory = output / str(self.notes.repository)
        for directory_name, plan in published.items():
            self.write_page(repository_directory / directory_name, plan.page.html)
        repository = RepositorySummary.over_plans(
            str(self.notes.repository),
            self.address.repository_url(self.notes.repository),
            [plan.summary for plan in published.values()],
            list(skipped.values()),
        )
        index = RepositoryIndexPage(
            repository,
            self.address.hub_url,
            self.stylesheet_url,
            api_root=self.address.api_root,
        )
        self.write_page(repository_directory, index.render())
        return repository

    def skipped_page_of(self, source: PlanSource) -> SkippedPage | None:
        """
        :param source: The plan to check.
        :return: Why it is left out of the site, logging it, or ``None`` when its
            manifest passes validation, or fails it only where an item shows a blocker,
            which is logged too.
        """
        site_path = f"{self.notes.repository}/{source.directory_name}"
        problems = PlanValidator(
            source.manifest,
            self.plan_directory,
            configuration=ValidationConfiguration.from_playbook(DefaultPlaybook()),
        ).problems
        for problem in problems:
            if problem.item_blocker is not None:
                logger.warning(f"{site_path}: {problem.item_blocker}")
        problems = [problem for problem in problems if problem.item_blocker is None]
        if not problems:
            return None
        page = SkippedPage(
            site_path=site_path,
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
            model_scale=self.model_scale,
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
        return PublishedPlan(
            page=page,
            summary=summary,
            dependencies=renderer.dependencies,
            directory_name=source.directory_name,
        )

    def work_for(self, owner: GitHubAccount | None) -> RepositoryWork:
        """
        :param owner: The account the work is ranked for, ``None`` when it is unknown.
        :return: What the repository holds to work on: the plans :meth:`build`
            rendered and its open issues.
        """
        return RepositoryWork(
            self.notes.repository,
            tuple(plan.dependencies for plan in self.published_plans.values()),
            tuple(self.pull_request_source.open_issues(self.notes.repository)),
            owner,
        )

    def entry_point_of(self, task: PlanItemTask) -> TaskEntryPoint:
        """
        :param task: A task on an item of a plan :meth:`build` rendered.
        :return: The item's card on that plan's page, and what starts or resolves it.
        """
        published = self.published_plans[task.plan.id]
        return TaskEntryPoint.on_item_card(
            task,
            published.page.cards_by_identifier[task.item.identifier],
            self.address.item_url(
                self.notes.repository, published.directory_name, task.item.identifier
            ),
        )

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

    priority_policy: PriorityPolicy | None = None
    """
    The policy what to work on next is ranked by, ``None`` to publish no ranking.
    """

    built_repositories: dict[Repository, RepositorySite] = field(
        init=False, default_factory=dict
    )
    """
    Each repository whose plans :meth:`build` rendered.
    """

    def build(self, output: Path) -> SiteSummary:
        """
        Render every repository, then the ranking of what to work on next when
        :attr:`priority_policy` is given, the hub linking them and the stylesheet every
        page links, then the site's digest.

        :param output: The directory to write the site into.
        :return: The site's summary, holding every repository's card in the hub file's
            order.
        """
        with tempfile.TemporaryDirectory() as scratch:
            repositories = [
                self.build_repository(
                    Repository.parse(repository), Path(scratch) / str(position), output
                )
                for position, repository in enumerate(self.hub.repositories)
            ]
        summary = SiteSummary.over_repositories(repositories)
        ranking_panel = (
            None
            if self.priority_policy is None
            else RankingPanel(
                self.write_recommendations(output, self.priority_policy),
                self.recommendations_url,
            )
        )
        self.write_page(
            output,
            HubPage(
                summary,
                self.stylesheet_url,
                api_root=self.address.api_root,
                ranking_panel=ranking_panel,
            ).render(),
        )
        TextFile(output / SiteFile.STYLESHEET).write(SiteStylesheet().render())
        (output / SiteFile.NO_JEKYLL).touch()
        SiteDigest(output).write()
        return summary

    def build_repository(
        self, repository: Repository, scratch: Path, output: Path
    ) -> RepositorySummary:
        """
        :param repository: The repository to publish.
        :param scratch: A directory of its own to fetch the notes into.
        :param output: The site's root directory.
        :return: The repository's card, left out when the site may not publish it or its
            notes cannot be read.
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
            site = RepositorySite(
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
        summary = site.build(output)
        self.built_repositories[repository] = site
        return summary

    @staticmethod
    def read_priority_policy(
        registry: Repository, remote_root: str = GitHubAddress.WEB
    ) -> PriorityPolicy | None:
        """
        :param registry: The repository whose notes hold the hub file.
        :param remote_root: Where repositories are fetched from, as
            :meth:`Repository.clone_url_under` takes it.
        :raises RegistryUnreadableError: If the registry's notes branch cannot be
            fetched.
        :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
        :return: The policy the registry's notes hold, ``None`` when they hold none.
        """
        policy_text = NotesBranch.read_registry_file(
            registry, RecommenderProjectLocation.PRIORITY_POLICY, remote_root
        )
        return None if policy_text is None else PriorityPolicy.from_yaml(policy_text)

    @property
    def recommendations_url(self) -> str:
        """
        The address of the file holding the ranking of what to work on next.
        """
        return f"{self.address.hub_url}{SiteFile.RECOMMENDATIONS}"

    def write_recommendations(
        self, output: Path, policy: PriorityPolicy
    ) -> Recommendations:
        """
        Rank what the built repositories hold to work on and write the ranking as
        :attr:`SiteFile.RECOMMENDATIONS`.

        :param output: The site's root directory.
        :param policy: The policy to rank by.
        :return: The ranking as written.
        """
        owner = self.pull_request_source.account()
        ranked_work = WorkRanker(policy).rank(
            site.work_for(owner) for site in self.built_repositories.values()
        )
        recommendations = Recommendations.from_ranked_work(
            ranked_work,
            self.entry_point_of,
            policy.awaiting_review_limit,
            self.built_at,
        )
        TextFile(output / SiteFile.RECOMMENDATIONS).write(
            f"{json.dumps(recommendations.to_json(), indent=2)}\n"
        )
        return recommendations

    def entry_point_of(self, task: WorkTask) -> TaskEntryPoint:
        """
        :param task: A task drawn from a repository :meth:`build` rendered.
        :return: Where the owner takes it up: its item's card and what the card
            offers, or its issue.
        """
        match task:
            case PlanItemTask():
                return self.built_repositories[task.repository].entry_point_of(task)
            case IssueTask():
                return TaskEntryPoint(task.issue.url)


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
    parser.add_argument(
        "--response-store",
        type=Path,
        default=None,
        help="The file keeping GitHub's answers between builds",
    )
    arguments = parser.parse_args()
    response_store = (
        None
        if arguments.response_store is None
        else ResponseStore.from_file(arguments.response_store)
    )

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
    priority_policy = HubSite.read_priority_policy(
        Repository.parse(arguments.registry), arguments.remote_root
    )
    site = HubSite(
        address=SiteAddress(site_url),
        pull_request_source=GitHubPullRequestSource(
            client=GitHubRestClient(response_store=response_store),
            reads_mergeable_states=True,
            reads_changed_line_counts=priority_policy is not None,
            reads_review_threads=priority_policy is not None,
        ),
        hub=hub,
        publication_scope=PublicRepositoriesOnly(),
        remote_root=arguments.remote_root,
        priority_policy=priority_policy,
    )
    summary = site.build(arguments.output)
    logger.info(f"published {summary.progress_label} to {arguments.output}")
    if response_store is not None:
        response_store.write_to(arguments.response_store)
        logger.info(
            f"{len(response_store.unchanged_reads)} GitHub reads were answered as "
            f"unchanged; {len(response_store.responses)} answers kept"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
