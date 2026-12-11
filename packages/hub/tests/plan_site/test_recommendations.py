"""
Tests for the ranking of what to work on next as the site build publishes it: the file
the hub reads and the hub's panel showing it, on the public and the local site, and the
panel in the browser.
"""

from __future__ import annotations

import dataclasses
import html
import json
import mimetypes
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from http import HTTPMethod, HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml
from playwright.sync_api import Locator, Page, Route, expect

from basstler.github.issue import AuthoredIssue
from basstler.github.repository import Repository
from basstler.locations import ProjectLocation
from basstler.plan.model import ItemStatus, ManifestKey, PlanDocument
from basstler.plan.structure import Plan
from basstler.plan.work_classification import WorkKind
from basstler.plan_site.__main__ import HubSite, PlanSource, SiteDigest, SiteFile
from basstler.plan_site.cards import ResolveAction, ResolveLabel
from basstler.plan_site.hub import PlanHub, SiteAddress
from basstler.plan_site.hub_page import HubPage, SiteSummary
from basstler.plan_site.local_build import build_local_site
from basstler.plan_site.local_repositories import RepositorySelection
from basstler.plan_site.local_server import BuiltPage
from basstler.plan_site.local_site import LocalBuildAttribute
from basstler.plan_site.locations import SiteProjectLocation, SiteTemplate
from basstler.plan_site.publication_scope import (
    EveryRepository,
    PublicRepositoriesOnly,
)
from basstler.plan_site.recommendations import (
    DayQueue,
    HubTab,
    RankingAddressParameter,
    RankingFinding,
    RankingPanel,
    RankingPanelAttribute,
    Recommendations,
    TasksOfOneKind,
)
from basstler.recommender.locations import RecommenderProjectLocation
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.recommender.work_ranker import WorkRanker
from basstler.recommender.work_task import (
    IssueTask,
    PullRequestStageTask,
    WaitingReason,
    WaitingWork,
)
from basstler.render_common import TemplatePage
from basstler.text_file import TextFile

from basstler_testing.constants.paths import (
    DatasetLocation,
    PriorityPolicyFile,
    RecordedRankedWorkAnswer,
)
from basstler_testing.constants.site import SitePlan, SiteRepository, SiteSampleText
from basstler_testing.github.visibility_client import visibility_client
from basstler_testing.plan.first_plan import FIRST_PLAN
from basstler_testing.plan_site.notes_remote import publish_notes
from basstler_testing.recorded_pull_requests import RecordedPullRequestSource

NOTES_REPOSITORY = SiteRepository.NOTES.value
"""
The repository whose notes hold the dataset's plans, the hub file and the policy.
"""

POLICY_TEXT = TextFile(PriorityPolicyFile.RANKING.value).read()
"""
A policy giving daily slots to every task source the ranking has.
"""

RANKING_FILE_URL = f"{SiteSampleText.SITE_URL}{SiteFile.RECOMMENDATIONS}"
"""
Where the site under test serves the ranking's file.
"""

STYLESHEET_URL = f"{SiteSampleText.SITE_URL}{SiteFile.STYLESHEET}"
"""
Where the site under test serves its stylesheet.
"""

OPEN_ITEM = FIRST_PLAN.items[1]
"""
The first plan's item whose pull request is an open draft, which the second plan's one
item waits on.
"""

UNASSIGNED_ISSUE, ASSIGNED_ISSUE = (
    AuthoredIssue.from_json(issue)
    for issue in json.loads(
        TextFile(RecordedRankedWorkAnswer.OPEN_ISSUES.value).read()
    )[:2]
)
"""
The dataset's first two issues someone else opened: one assigned to nobody, one assigned
to another account.
"""

[PRIVATE_ITEM_TITLE] = [
    item.title
    for source in PlanSource.every_plan_in(DatasetLocation.SITE_PRIVATE_PLANS.value)
    for item in Plan.from_mapping(source.manifest).items
]
"""
The title of the private repository's one item, which is ready to start.
"""

# %% the built site


def dataset_plans() -> dict[Path, str]:
    """
    :return: The dataset's plans files, by their path inside the plans directory.
    """
    return {
        path.relative_to(DatasetLocation.SITE_PLANS.value): TextFile(path).read()
        for path in DatasetLocation.SITE_PLANS.value.rglob("*")
        if path.is_file()
    }


def publish_registry(
    remote_root: Path,
    plans: dict[Path, str],
    listed: tuple[Repository, ...] = (NOTES_REPOSITORY,),
) -> Path:
    """
    Make the notes repository's notes hold plans, a hub file listing repositories, and
    the policy.

    :param remote_root: An empty directory standing in for GitHub.
    :param plans: The plans files, by their path inside the plans directory.
    :param listed: The repositories the hub file lists.
    :return: *remote_root*.
    """
    hub = PlanHub(
        registry=str(NOTES_REPOSITORY),
        repositories=[str(repository) for repository in listed],
        site_url=SiteSampleText.SITE_URL.value,
    )
    publish_notes(
        remote_root,
        NOTES_REPOSITORY,
        {
            **plans,
            SiteProjectLocation.PLAN_HUB.relative_to(
                ProjectLocation.PLANS
            ): hub.to_text(),
            RecommenderProjectLocation.PRIORITY_POLICY.relative_to(
                ProjectLocation.PLANS
            ): POLICY_TEXT,
        },
    )
    return remote_root


def hub_site_over(
    remote_root: Path, pull_request_source: RecordedPullRequestSource
) -> HubSite:
    """
    :param remote_root: The directory :func:`publish_registry` filled.
    :param pull_request_source: The live state of the plans' pull requests.
    :return: The site over the registry, ranking by its policy.
    """
    hub = PlanHub.from_registry(NOTES_REPOSITORY, str(remote_root))
    return HubSite(
        address=SiteAddress(hub.site_url),
        pull_request_source=pull_request_source,
        hub=hub,
        publication_scope=EveryRepository(),
        remote_root=str(remote_root),
        priority_policy=HubSite.read_priority_policy(
            NOTES_REPOSITORY, str(remote_root)
        ),
    )


def published_recommendations(site_directory: Path) -> Recommendations:
    """
    :param site_directory: The directory a ranking site was built into.
    :return: The ranking it publishes, read back from its file.
    """
    return Recommendations.from_json(
        json.loads(TextFile(site_directory / SiteFile.RECOMMENDATIONS).read())
    )


@pytest.fixture
def registry_remotes(tmp_path: Path) -> Path:
    """
    A directory standing in for GitHub, where the notes repository's notes hold the
    dataset's plans, a hub file listing that repository, and the policy.
    """
    return publish_registry(tmp_path / "remotes", dataset_plans())


@pytest.fixture
def hub_site(
    registry_remotes: Path, pull_request_source: RecordedPullRequestSource
) -> HubSite:
    """
    The site over the registry, ranking by its policy, where two issues are open on the
    notes repository.
    """
    pull_request_source.issues[NOTES_REPOSITORY] = [UNASSIGNED_ISSUE, ASSIGNED_ISSUE]
    return hub_site_over(registry_remotes, pull_request_source)


@pytest.fixture
def built_site(hub_site: HubSite, tmp_path: Path) -> Path:
    """
    The directory :func:`hub_site` was built into.
    """
    output = tmp_path / "site"
    hub_site.build(output)
    return output


@pytest.fixture
def built(hub_site: HubSite, tmp_path: Path) -> SiteSummary:
    """
    The summary of :func:`hub_site` built into a directory of its own.
    """
    return hub_site.build(tmp_path / "summarised-site")


@pytest.fixture
def recommendations(built_site: Path) -> Recommendations:
    """
    The ranking the built site publishes, read back from its file.
    """
    return published_recommendations(built_site)


# %% the registry's policy


def test_the_registrys_policy_is_read_from_its_notes(registry_remotes: Path):
    """
    The policy is the one the notes' file holds.
    """
    policy = HubSite.read_priority_policy(NOTES_REPOSITORY, str(registry_remotes))
    assert policy == PriorityPolicy.from_yaml(POLICY_TEXT)


def test_a_registry_without_a_policy_file_has_no_policy(dataset_remotes: Path):
    """
    The dataset's notes hold plans and no policy.
    """
    assert HubSite.read_priority_policy(NOTES_REPOSITORY, str(dataset_remotes)) is None


# %% the published ranking


def test_the_build_publishes_every_task_first_ranked_first(
    recommendations: Recommendations,
):
    """
    The issue ranks as a bug before the open item, which names no kind; the second
    plan's item is not startable behind a draft.
    """
    assert [task.title for task in recommendations.tasks] == [
        UNASSIGNED_ISSUE.title,
        OPEN_ITEM.title,
    ]


def test_a_plan_items_task_links_its_card_and_gives_the_cards_command(
    hub_site: HubSite, recommendations: Recommendations
):
    """
    The task's page is the item's card on its plan's page, and its command the one that
    card offers.
    """
    task = recommendations.tasks[1]
    plan = hub_site.built_repositories[NOTES_REPOSITORY].published_plans[SitePlan.FIRST]
    action = plan.page.cards_by_identifier[OPEN_ITEM.identifier].action
    assert (task.page_url, task.action_label, task.command) == (
        hub_site.address.item_url(
            NOTES_REPOSITORY, SitePlan.FIRST, OPEN_ITEM.identifier
        ),
        action.label,
        action.command,
    )


def test_a_stage_of_an_item_whose_status_still_says_not_started_gives_the_resolve_command(
    tmp_path: Path, pull_request_source: RecordedPullRequestSource
):
    """
    The item's pull request is already open while ``plan.yaml`` still records the item
    as not started.

    Its card would start it; its pull request's stage is resolved instead.
    """
    plans = dataset_plans()
    manifest_path = Path(SitePlan.FIRST) / PlanDocument.MANIFEST
    manifest = yaml.safe_load(plans[manifest_path])
    for item in manifest[ManifestKey.ITEMS.key]:
        if item[ManifestKey.IDENTIFIER.key] == OPEN_ITEM.identifier:
            item[ManifestKey.STATUS.key] = ItemStatus.NOT_STARTED.value
    plans[manifest_path] = yaml.safe_dump(manifest)
    site = hub_site_over(
        publish_registry(tmp_path / "remotes", plans), pull_request_source
    )
    site.build(tmp_path / "site")

    (task,) = published_recommendations(tmp_path / "site").tasks
    action = ResolveAction(
        ResolveLabel.RESOLVE,
        SitePlan.FIRST,
        OPEN_ITEM.identifier,
        difficulty=OPEN_ITEM.difficulty,
    )
    assert (task.action_label, task.command) == (action.label, action.command)


def test_a_task_links_the_page_its_plan_is_published_under(
    tmp_path: Path, pull_request_source: RecordedPullRequestSource
):
    """
    The first plan is kept in a directory not named after its id, which its page is
    published under.
    """
    directory_name = "kept-under-another-name"
    plans = {
        Path(directory_name) / path.relative_to(SitePlan.FIRST): text
        for path, text in dataset_plans().items()
        if path.is_relative_to(SitePlan.FIRST)
    }
    site = hub_site_over(
        publish_registry(tmp_path / "remotes", plans), pull_request_source
    )
    site.build(tmp_path / "site")

    (task,) = published_recommendations(tmp_path / "site").tasks
    assert task.page_url == site.address.item_url(
        NOTES_REPOSITORY, directory_name, OPEN_ITEM.identifier
    )


def test_an_issues_task_links_the_issue_and_gives_no_command(
    recommendations: Recommendations,
):
    """
    No plan item holds the issue, so nothing starts or resolves it.
    """
    task = recommendations.tasks[0]
    assert (task.page_url, task.action_label, task.command) == (
        UNASSIGNED_ISSUE.url,
        None,
        None,
    )


def test_a_pull_requests_task_links_its_pull_request(
    hub_site: HubSite, recommendations: Recommendations
):
    """
    The item's card is the task's page; its open pull request is linked beside it.
    """
    plan = hub_site.built_repositories[NOTES_REPOSITORY].published_plans[SitePlan.FIRST]
    [item] = [
        item
        for item in plan.dependencies.plan.items
        if item.identifier == OPEN_ITEM.identifier
    ]
    assert recommendations.tasks[1].pull_request_url == item.pull_request_reference.url


def test_a_task_without_a_pull_request_links_none(recommendations: Recommendations):
    """
    An issue's task has no pull request.
    """
    assert recommendations.tasks[0].pull_request_url is None


def test_a_task_is_published_with_the_source_that_drew_it(
    recommendations: Recommendations,
):
    """
    The issue comes from the issues, the open item from the pull request stages.
    """
    assert [task.task_source_name for task in recommendations.tasks] == [
        IssueTask.source_name,
        PullRequestStageTask.source_name,
    ]


def test_an_item_of_another_plan_waiting_on_a_task_counts_as_its_leverage(
    recommendations: Recommendations,
):
    """
    The second plan's one item depends on the open item.
    """
    assert recommendations.tasks[1].leverage == 1


def test_the_days_queue_is_published_in_the_order_of_the_policys_slots(
    recommendations: Recommendations,
):
    """
    The policy lists the pull request stages' slots before the issues'.
    """
    assert recommendations.diverse_day.tasks == (
        recommendations.tasks[1],
        recommendations.tasks[0],
    )


def test_the_queue_of_each_choice_of_day_is_published(
    recommendations: Recommendations,
):
    """
    The published days are the ranker's choices, the diverse day first.
    """
    choices = WorkRanker(PriorityPolicy.from_yaml(POLICY_TEXT)).day_choices
    assert [(day.basis, day.label) for day in recommendations.day_queues] == [
        (choice.basis, choice.label) for choice in choices
    ]


def test_the_diverse_day_is_offered_first(recommendations: Recommendations):
    """
    The hub's choice of day opens on the diverse day.
    """
    assert recommendations.day_queues[0] == recommendations.diverse_day


def test_the_days_point_budget_is_the_policys(recommendations: Recommendations):
    """
    The budget is read from the policy the build ranked by.
    """
    policy = PriorityPolicy.from_yaml(POLICY_TEXT)
    assert (
        recommendations.maximum_point_budget_for_the_day
        == policy.daily_queue.maximum_point_budget_for_the_day
    )


def test_an_issue_assigned_to_someone_else_is_published_as_waiting(
    recommendations: Recommendations,
):
    """
    It is no task, and says what it waits on.
    """
    assert recommendations.waiting == (
        WaitingWork(
            repository=NOTES_REPOSITORY,
            title=ASSIGNED_ISSUE.title,
            page_url=ASSIGNED_ISSUE.url,
            reason=WaitingReason.ASSIGNEE,
        ),
    )


def test_the_ranking_carries_the_time_the_site_was_built(
    hub_site: HubSite, recommendations: Recommendations
):
    """
    The pages read the ranking's age from its file.
    """
    assert recommendations.built_at == hub_site.built_at


def test_the_ranking_carries_the_policys_awaiting_review_limit(
    recommendations: Recommendations,
):
    """
    The limit is read from the policy the build ranked by.
    """
    policy = PriorityPolicy.from_yaml(POLICY_TEXT)
    assert recommendations.awaiting_review_limit == policy.awaiting_review_limit


def test_each_task_is_published_with_its_place_in_the_ranking(
    recommendations: Recommendations,
):
    """
    The first ranked task is the first.
    """
    assert [task.rank for task in recommendations.tasks] == list(
        range(1, len(recommendations.tasks) + 1)
    )


def test_a_task_says_whether_it_starts_new_work(recommendations: Recommendations):
    """
    The issue starts new work; moving the open item's pull request on does not.
    """
    assert [task.starts_new_work for task in recommendations.tasks] == [
        IssueTask.starts_new_work,
        PullRequestStageTask.starts_new_work,
    ]


# %% work in progress against the limit


def waiting_for(*reasons: WaitingReason) -> tuple[WaitingWork, ...]:
    """
    :param reasons: What each piece of waiting work waits on.
    :return: One piece of waiting work per reason.
    """
    return tuple(
        WaitingWork(
            repository=NOTES_REPOSITORY,
            title=f"waiting {position}",
            page_url=f"{SiteSampleText.SITE_URL}{position}",
            reason=reason,
        )
        for position, reason in enumerate(reasons)
    )


def test_only_pull_requests_waiting_for_review_count_against_the_limit(
    recommendations: Recommendations,
):
    """
    Of two pull requests waiting for review, one whose checks run and an assigned issue,
    the two count.
    """
    ranking = dataclasses.replace(
        recommendations,
        waiting=waiting_for(
            WaitingReason.REVIEW,
            WaitingReason.CHECKS_RUNNING,
            WaitingReason.REVIEW,
            WaitingReason.ASSIGNEE,
        ),
    )
    assert ranking.awaiting_review_count == 2


@pytest.mark.parametrize(
    ("limit", "is_exceeded"),
    [(1, True), (2, False), (3, False)],
    ids=["below the count", "equal to the count", "above the count"],
)
def test_the_limit_is_exceeded_once_more_wait_than_it_allows(
    recommendations: Recommendations, limit: int, is_exceeded: bool
):
    """
    Two pull requests wait for review.
    """
    ranking = dataclasses.replace(
        recommendations,
        waiting=waiting_for(WaitingReason.REVIEW, WaitingReason.REVIEW),
        awaiting_review_limit=limit,
    )
    assert ranking.is_over_awaiting_review_limit is is_exceeded


# %% the ranked list by kind


def test_the_tasks_are_grouped_by_kind_in_rank_order(
    recommendations: Recommendations,
):
    """
    A bug, a task of no kind, another bug and a feature: each kind is listed where its
    first task ranks, holding its tasks in rank order.
    """
    first, second = recommendations.tasks
    bug, no_kind, other_bug, feature = (
        dataclasses.replace(first, kind=WorkKind.BUG),
        dataclasses.replace(second, kind=None),
        dataclasses.replace(second, title="another bug", kind=WorkKind.BUG),
        dataclasses.replace(first, title="a feature", kind=WorkKind.FEATURE),
    )
    ranking = dataclasses.replace(
        recommendations, tasks=(bug, no_kind, other_bug, feature)
    )
    assert ranking.tasks_by_kind == (
        TasksOfOneKind(WorkKind.BUG, (bug, other_bug)),
        TasksOfOneKind(None, (no_kind,)),
        TasksOfOneKind(WorkKind.FEATURE, (feature,)),
    )


def test_only_tasks_with_a_finding_are_listed_to_fix(recommendations: Recommendations):
    """
    The issue has no finding; the open item names no kind.
    """
    assert recommendations.tasks_to_fix == (recommendations.tasks[1],)


# %% the hub page


def test_the_hub_shows_every_task_with_why_it_is_actionable_and_its_command(
    built_site: Path, recommendations: Recommendations
):
    """
    Each task's title, why the owner can act on it and its command are on the hub.
    """
    page = TextFile(built_site / SiteFile.PAGE).read()
    expected = [
        text
        for task in recommendations.tasks
        for text in (task.title, task.actionable_because, task.command)
        if text is not None
    ]
    assert [text for text in expected if html.escape(text) not in page] == []


def test_the_hub_lists_the_waiting_work_with_what_it_waits_on(built_site: Path):
    """
    The assigned issue is linked beside its reason.
    """
    page = TextFile(built_site / SiteFile.PAGE).read()
    assert f'href="{ASSIGNED_ISSUE.url}"' in page
    assert WaitingReason.ASSIGNEE.value in page


def test_the_hub_shows_a_finding_with_how_to_fix_it(
    built: SiteSummary, recommendations: Recommendations
):
    """
    Both what is wrong and its correction are on the hub.
    """
    finding = RankingFinding(
        message="the item has an unknown focus", correction="declare it"
    )
    with_finding = dataclasses.replace(
        recommendations,
        tasks=(dataclasses.replace(recommendations.tasks[1], findings=(finding,)),),
    )
    page = HubPage(
        built,
        STYLESHEET_URL,
        ranking_panel=RankingPanel(with_finding, RANKING_FILE_URL),
    ).render()
    assert finding.message in page
    assert finding.correction in page


def test_the_hub_reads_the_ranking_from_its_file_on_the_site(
    hub_site: HubSite, built_site: Path
):
    """
    The page's script fetches the file the build wrote beside it.
    """
    page = TextFile(built_site / SiteFile.PAGE).read()
    assert json.dumps(hub_site.recommendations_url) in page


def test_the_ranking_has_no_page_of_its_own(built_site: Path):
    """
    The hub holds the ranking; only its file is written beside the hub.
    """
    assert not (built_site / "recommendations.html").exists()


def test_builds_at_different_times_of_the_same_ranking_have_the_same_digest(
    hub_site: HubSite, tmp_path: Path
):
    """
    Only the build time differs, so a deploy is skipped.
    """
    later = dataclasses.replace(hub_site, built_at=datetime(2030, 1, 1, tzinfo=UTC))

    hub_site.build(tmp_path / "first")
    later.build(tmp_path / "second")

    assert SiteDigest(tmp_path / "first").value == SiteDigest(tmp_path / "second").value


def test_a_build_without_a_policy_publishes_no_ranking(
    hub_site: HubSite, registry_remotes: Path, tmp_path: Path
):
    """
    The file is not written, and the hub shows no ranking.
    """
    output = tmp_path / "site-without-ranking"
    HubSite(
        address=hub_site.address,
        pull_request_source=hub_site.pull_request_source,
        hub=hub_site.hub,
        publication_scope=EveryRepository(),
        remote_root=str(registry_remotes),
    ).build(output)
    assert not (output / SiteFile.RECOMMENDATIONS).exists()
    assert hub_site.recommendations_url not in TextFile(output / SiteFile.PAGE).read()


# %% the local site and private repositories


def test_the_local_selection_reads_the_registrys_policy(registry_remotes: Path):
    """
    The policy is the one the registry's notes hold.
    """
    selection = RepositorySelection(
        registry=NOTES_REPOSITORY, remote_root=str(registry_remotes)
    )
    assert selection.priority_policy() == PriorityPolicy.from_yaml(POLICY_TEXT)


def test_a_local_selection_without_a_registry_has_no_policy():
    """
    Without a registry there are no notes to read a policy from.
    """
    assert RepositorySelection().priority_policy() is None


@pytest.fixture
def private_registry_remotes(tmp_path: Path) -> Path:
    """
    A directory standing in for GitHub, where the registry's hub file lists the notes
    repository and a private one whose one plan has an item ready to start.
    """
    remote_root = publish_registry(
        tmp_path / "remotes",
        dataset_plans(),
        listed=(NOTES_REPOSITORY, SiteRepository.PRIVATE.value),
    )
    private_plans = DatasetLocation.SITE_PRIVATE_PLANS.value
    publish_notes(
        remote_root,
        SiteRepository.PRIVATE.value,
        {
            path.relative_to(private_plans): TextFile(path).read()
            for path in private_plans.rglob("*")
            if path.is_file()
        },
    )
    return remote_root


def test_the_local_site_ranks_the_work_of_private_repositories(
    private_registry_remotes: Path, tmp_path: Path
):
    """
    The local build reads the registry's policy and ranks the private plan's item.
    """
    output = tmp_path / "site"
    selection = RepositorySelection(
        registry=NOTES_REPOSITORY,
        narrowed_to=(NOTES_REPOSITORY, SiteRepository.PRIVATE.value),
        remote_root=str(private_registry_remotes),
    )
    build_local_site(
        selection,
        SiteAddress(SiteSampleText.SITE_URL.value),
        RecordedPullRequestSource(),
        output,
        priority_policy=selection.priority_policy(),
    )
    titles = [task.title for task in published_recommendations(output).tasks]
    assert PRIVATE_ITEM_TITLE in titles


def test_the_public_site_never_ranks_the_work_of_a_private_repository(
    private_registry_remotes: Path,
    pull_request_source: RecordedPullRequestSource,
    tmp_path: Path,
):
    """
    The private repository is not published, so its item's title is nowhere in the
    ranking.
    """
    site = dataclasses.replace(
        hub_site_over(private_registry_remotes, pull_request_source),
        publication_scope=PublicRepositoriesOnly(
            visibility_client(
                public=[NOTES_REPOSITORY], private=[SiteRepository.PRIVATE.value]
            )
        ),
    )
    site.build(tmp_path / "site")
    ranking = TextFile(tmp_path / "site" / SiteFile.RECOMMENDATIONS).read()
    assert PRIVATE_ITEM_TITLE not in ranking


CLIPBOARD_RECORDER = Path(__file__).with_name("clipboard_recorder.js")
"""
The script standing in for the browser's clipboard, recording what is copied.
"""

PAGE_FITS_ITS_WIDTH = Path(__file__).with_name("page_fits_its_width.js")
"""
The script saying whether the page is no wider than the browser's window.
"""

PHONE_VIEWPORT = {"width": 390, "height": 844}
"""
The size of a phone's screen held upright, in CSS pixels.
"""


# %% the hub in the browser


@dataclass
class ServedSite:
    """
    The built site served at its address, its ranking's file answered as a test sets it,
    every other address refused.
    """

    page: Page
    """
    The browser page the site is opened in.
    """

    site_directory: Path
    """
    The directory the site was built into.
    """

    rankings: list[Recommendations] = field(default_factory=list)
    """
    What the ranking's file answers, one read each, the last for every later read; the
    built file while empty.
    """

    posts: list[str] = field(default_factory=list)
    """
    Every address the page posted to, in order.
    """

    def __post_init__(self) -> None:
        self.page.route("**/*", self.answer)

    def answer(self, route: Route) -> None:
        """
        Answer one request the page makes.
        """
        url = route.request.url.split("?")[0].split("#")[0]
        if not url.startswith(SiteSampleText.SITE_URL):
            route.abort()
            return
        if route.request.method == HTTPMethod.POST:
            self.posts.append(url)
            route.fulfill(status=HTTPStatus.OK, body="")
            return
        relative = url.removeprefix(SiteSampleText.SITE_URL)
        if relative == SiteFile.RECOMMENDATIONS.as_posix() and self.rankings:
            ranking = (
                self.rankings.pop(0) if len(self.rankings) > 1 else self.rankings[0]
            )
            route.fulfill(
                content_type="application/json", body=json.dumps(ranking.to_json())
            )
            return
        path = self.site_directory / (relative or SiteFile.PAGE)
        if path.is_dir():
            path = path / SiteFile.PAGE
        if not path.is_file():
            route.fulfill(status=HTTPStatus.NOT_FOUND, body="")
            return
        content_type, _ = mimetypes.guess_type(path.name)
        route.fulfill(content_type=content_type, body=path.read_bytes())

    def open(self, fragment: str = "") -> None:
        """
        Open the hub, with *fragment* as its address's fragment.
        """
        self.page.goto(f"{SiteSampleText.SITE_URL}{fragment}")


def write_hub(site_directory: Path, summary: SiteSummary, panel: RankingPanel) -> None:
    """
    Write the hub page showing *panel* over the built site's own hub.
    """
    TextFile(site_directory / SiteFile.PAGE).write(
        HubPage(summary, STYLESHEET_URL, ranking_panel=panel).render()
    )


def later(ranking: Recommendations) -> Recommendations:
    """
    :return: *ranking* as a build an hour later published it.
    """
    return dataclasses.replace(ranking, built_at=ranking.built_at + timedelta(hours=1))


def ranking_status(page: Page) -> Locator:
    """
    :return: The text saying whether a newer ranking is ready or awaited.
    """
    return page.locator(f"[{RankingPanelAttribute.STATUS}]")


@pytest.fixture
def served(browser_page: Page, built_site: Path) -> ServedSite:
    """
    The built site served at its address.
    """
    return ServedSite(browser_page, built_site)


# %% the day's tasks


def test_the_hub_leads_with_the_task_to_do_now(
    served: ServedSite, recommendations: Recommendations
):
    """
    The day's first task is the card under "Do this now".
    """
    served.open()
    expect(served.page.locator(".do-now h3:visible")).to_have_text(
        recommendations.diverse_day.tasks[0].title
    )


def another_day_than_the_first(recommendations: Recommendations) -> DayQueue:
    """
    :return: The first published day whose first task differs from the diverse day's.
    """
    return next(
        day
        for day in recommendations.day_queues
        if day.tasks and day.tasks[0] != recommendations.diverse_day.tasks[0]
    )


def choose_day(served: ServedSite, day: DayQueue) -> None:
    """
    Choose *day* in the hub's choice of day.
    """
    served.page.locator(f"[{RankingPanelAttribute.DAY_CHOICE}]").select_option(
        day.identifier
    )


def test_choosing_another_day_shows_its_queue_at_once(
    served: ServedSite, recommendations: Recommendations
):
    day = another_day_than_the_first(recommendations)
    served.open()
    choose_day(served, day)
    expect(served.page.locator(".do-now h3:visible")).to_have_text(day.tasks[0].title)


def test_why_a_pull_requests_task_is_actionable_links_its_pull_request(
    served: ServedSite, recommendations: Recommendations
):
    """
    The reason naming the pull request opens it.
    """
    [task] = [task for task in recommendations.tasks if task.pull_request_url]
    served.open()
    expect(
        served.page.locator(f'a[href="{task.pull_request_url}"]:visible').first
    ).to_have_text(task.actionable_because)


def test_the_chosen_day_is_kept_when_the_hub_is_opened_again(
    served: ServedSite, recommendations: Recommendations
):
    day = another_day_than_the_first(recommendations)
    served.open()
    choose_day(served, day)
    served.page.reload()
    expect(served.page.locator(f"[{RankingPanelAttribute.DAY_CHOICE}]")).to_have_value(
        day.identifier
    )
    expect(served.page.locator(".do-now h3:visible")).to_have_text(day.tasks[0].title)


def test_a_tasks_action_button_copies_its_command(
    served: ServedSite, recommendations: Recommendations
):
    """
    The open item's pull request stage leads the day's queue; its action copies its
    command.
    """
    served.page.add_init_script(path=CLIPBOARD_RECORDER)
    served.open()
    served.page.locator(".do-now .task-actions .action-button:visible").click()
    assert served.page.evaluate("window.copiedTexts") == [
        recommendations.diverse_day.tasks[0].command
    ]


def test_new_work_asks_to_finish_or_park_one_first_over_the_limit(
    served: ServedSite,
    built: SiteSummary,
    built_site: Path,
    recommendations: Recommendations,
):
    """
    One pull request waits for review where the limit allows none: the issue, which
    starts new work, cannot be taken up; the open item's pull request still can.
    """
    over_limit = dataclasses.replace(
        recommendations,
        waiting=waiting_for(WaitingReason.REVIEW),
        awaiting_review_limit=0,
    )
    write_hub(built_site, built, RankingPanel(over_limit, RANKING_FILE_URL))
    served.open()
    buttons = served.page.locator(
        f"[{RankingPanelAttribute.TAB_PANEL}='{HubTab.RECOMMENDED}'] "
        ".recommended-task .task-actions .action-button"
    )
    expect(buttons).to_have_text(
        [
            "Finish or park one first"
            if task.starts_new_work
            else f"▸ {task.action_label}"
            for task in over_limit.tasks
        ]
    )


# %% the Recommended tab


def test_the_recommended_tab_lists_the_tasks_by_kind(
    served: ServedSite, recommendations: Recommendations
):
    """
    Choosing the tab shows a heading per kind, in the order the kinds first rank.
    """
    served.open()
    served.page.locator(f"[{RankingPanelAttribute.TAB}='{HubTab.RECOMMENDED}']").click()
    panel = served.page.locator(
        f"[{RankingPanelAttribute.TAB_PANEL}='{HubTab.RECOMMENDED}']"
    )
    expect(panel).to_be_visible()
    expect(panel.locator(".recommendations h2")).to_contain_text(
        [group.kind or "No kind" for group in recommendations.tasks_by_kind]
    )


def test_the_tasks_to_fix_fold_into_one_line_above_the_ranked_list(
    served: ServedSite, recommendations: Recommendations
):
    """
    However many tasks carry a finding, the list of them starts folded, naming how many.
    """
    served.open(f"#{HubTab.RECOMMENDED}")
    tasks_to_fix = served.page.locator(".tasks-to-fix")
    expect(tasks_to_fix).not_to_have_attribute("open", "")
    expect(tasks_to_fix.locator("summary")).to_have_text(
        f"Fix these so they rank well: {len(recommendations.tasks_to_fix)}"
    )
    expect(tasks_to_fix.locator("li").first).to_be_hidden()


def test_an_address_naming_the_recommended_tab_opens_it(served: ServedSite):
    """
    The repositories are hidden behind it.
    """
    served.open(f"#{HubTab.RECOMMENDED}")
    expect(
        served.page.locator(
            f"[{RankingPanelAttribute.TAB_PANEL}='{HubTab.RECOMMENDED}']"
        )
    ).to_be_visible()
    expect(
        served.page.locator(
            f"[{RankingPanelAttribute.TAB_PANEL}='{HubTab.REPOSITORIES}']"
        )
    ).to_be_hidden()


# %% keeping the ranking current


def test_a_newer_ranking_than_the_page_shows_is_offered(
    served: ServedSite, recommendations: Recommendations
):
    """
    The file names a later build than the page, so the page links its newer self.
    """
    newer = later(recommendations)
    served.rankings = [newer]
    served.open()
    link = ranking_status(served.page).locator("a")
    expect(link).to_be_visible()
    query = parse_qs(urlsplit(link.get_attribute("href")).query)
    [built_at] = query[RankingAddressParameter.BUILT_AT]
    assert datetime.fromisoformat(built_at) == newer.built_at


def test_the_ranking_the_page_shows_offers_nothing_newer(
    served: ServedSite, recommendations: Recommendations
):
    """
    The file holds the ranking the page was built with.
    """
    served.rankings = [recommendations]
    served.open()
    served.page.wait_for_load_state("networkidle")
    expect(ranking_status(served.page)).to_have_text("")


def test_refresh_waits_for_a_newer_ranking_then_shows_it(
    served: ServedSite,
    built: SiteSummary,
    built_site: Path,
    recommendations: Recommendations,
):
    """
    The file holds the same ranking for three reads, then a newer one.
    """
    write_hub(
        built_site,
        built,
        RankingPanel(
            recommendations,
            RANKING_FILE_URL,
            recheck_after_period=timedelta(milliseconds=50),
        ),
    )
    served.rankings = [recommendations] * 4 + [later(recommendations)]
    served.open()
    served.page.locator(f"[{RankingPanelAttribute.REFRESH}]").click()
    served.page.wait_for_url(f"**?{RankingAddressParameter.BUILT_AT}=*")


def test_refresh_says_when_no_newer_ranking_came(
    served: ServedSite,
    built: SiteSummary,
    built_site: Path,
    recommendations: Recommendations,
):
    """
    The file keeps the ranking the page shows past the longest wait.
    """
    panel = RankingPanel(
        recommendations,
        RANKING_FILE_URL,
        recheck_after_period=timedelta(milliseconds=50),
        longest_wait_time=timedelta(milliseconds=300),
    )
    write_hub(built_site, built, panel)
    served.rankings = [recommendations]
    served.open()
    served.page.locator(f"[{RankingPanelAttribute.REFRESH}]").click()
    expect(ranking_status(served.page)).to_have_text(
        "No newer ranking was built in"
        f" {panel.longest_wait_time.total_seconds() / 60:g} minutes."
    )


def test_refresh_on_the_local_site_asks_its_server_to_build_anew(
    served: ServedSite, built_site: Path, recommendations: Recommendations
):
    """
    The hub carries the build status the local server puts on every page.
    """
    hub = built_site / SiteFile.PAGE
    build_status = TemplatePage.render_named_template(
        SiteTemplate.LOCAL_BUILD_STATUS.name,
        built_at=None,
        failure=None,
        rebuilding=False,
        release_notice=None,
        local_build_attribute=LocalBuildAttribute,
    )
    TextFile(hub).write(BuiltPage(TextFile(hub).read()).with_build_status(build_status))
    served.rankings = [recommendations]
    served.open()
    served.page.locator(f"[{RankingPanelAttribute.REFRESH}]").click()
    expect(ranking_status(served.page)).to_have_text("Waiting for a newer ranking…")
    assert served.posts == [SiteSampleText.SITE_URL]


# %% phone width


def test_the_day_comes_first_and_nothing_overflows_at_phone_width(
    served: ServedSite,
):
    """
    The day's tasks stack above the tabs, and the page is no wider than the screen.
    """
    served.page.set_viewport_size(PHONE_VIEWPORT)
    served.open()
    today = served.page.locator(".today").bounding_box()
    tabs = served.page.locator(".hub-tabs").bounding_box()
    assert today["y"] + today["height"] <= tabs["y"]
    assert served.page.evaluate(TextFile(PAGE_FITS_ITS_WIDTH).read())


def test_a_hub_site_without_a_policy_has_no_panel(
    hub_site: HubSite, browser_page: Page, tmp_path: Path
):
    """
    The hub shows only its repositories.
    """
    output = tmp_path / "site-without-ranking"
    dataclasses.replace(hub_site, priority_policy=None).build(output)
    ServedSite(browser_page, output).open()
    expect(browser_page.locator(".today")).to_have_count(0)
