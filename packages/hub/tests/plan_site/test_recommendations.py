"""
Tests for the ranking of what to work on next as the site build publishes it: the file
the site's pages read, the page listing it and the hub's link to that page.
"""

from __future__ import annotations

import dataclasses
import html
import json
from pathlib import Path

import pytest
import yaml

from basstler.github.issue import AuthoredIssue
from basstler.locations import ProjectLocation
from basstler.plan.model import ItemStatus, ManifestKey, PlanDocument
from basstler.plan_site.__main__ import HubSite, SiteFile
from basstler.plan_site.cards import ResolveAction, ResolveLabel
from basstler.plan_site.hub import PlanHub, SiteAddress
from basstler.plan_site.locations import SiteProjectLocation
from basstler.plan_site.publication_scope import EveryRepository
from basstler.plan_site.recommendations import (
    RankingFinding,
    Recommendations,
    RecommendationsPage,
)
from basstler.recommender.locations import RecommenderProjectLocation
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.recommender.work_task import (
    IssueTask,
    PullRequestStageTask,
    WaitingReason,
    WaitingWork,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import (
    DatasetLocation,
    PriorityPolicyFile,
    RecordedRankedWorkAnswer,
)
from basstler_testing.constants.site import SitePlan, SiteRepository, SiteSampleText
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


def publish_registry(remote_root: Path, plans: dict[Path, str]) -> Path:
    """
    Make the notes repository's notes hold plans, a hub file listing that repository,
    and the policy.

    :param remote_root: An empty directory standing in for GitHub.
    :param plans: The plans files, by their path inside the plans directory.
    :return: *remote_root*.
    """
    hub = PlanHub(
        registry=str(NOTES_REPOSITORY),
        repositories=[str(NOTES_REPOSITORY)],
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
    assert recommendations.queue_of_the_day == (
        recommendations.tasks[1],
        recommendations.tasks[0],
    )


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


# %% the page


def test_the_page_lists_every_task_with_why_it_is_actionable_and_its_command(
    built_site: Path, recommendations: Recommendations
):
    """
    Each task's title, why the owner can act on it and its command are on the page.
    """
    page = TextFile(built_site / SiteFile.RECOMMENDATIONS_PAGE).read()
    expected = [
        text
        for task in recommendations.tasks
        for text in (task.title, task.actionable_because, task.command)
        if text is not None
    ]
    assert [text for text in expected if html.escape(text) not in page] == []


def test_the_page_lists_the_waiting_work_with_what_it_waits_on(built_site: Path):
    """
    The assigned issue is linked beside its reason.
    """
    page = TextFile(built_site / SiteFile.RECOMMENDATIONS_PAGE).read()
    assert f'href="{ASSIGNED_ISSUE.url}"' in page
    assert WaitingReason.ASSIGNEE.value in page


def test_the_page_shows_a_finding_with_how_to_fix_it(recommendations: Recommendations):
    """
    Both what is wrong and its correction are on the page.
    """
    finding = RankingFinding(
        message="the item has an unknown focus", correction="declare it"
    )
    with_finding = dataclasses.replace(
        recommendations,
        tasks=(dataclasses.replace(recommendations.tasks[1], findings=(finding,)),),
    )
    page = RecommendationsPage(
        with_finding, SiteSampleText.SITE_URL, SiteSampleText.SITE_URL
    ).render()
    assert finding.message in page
    assert finding.correction in page


def test_only_tasks_with_a_finding_are_listed_to_fix(recommendations: Recommendations):
    """
    The issue has no finding; the open item names no kind.
    """
    assert recommendations.tasks_to_fix == (recommendations.tasks[1],)


# %% the hub's link


def test_the_hub_links_the_page_when_the_build_ranks(
    hub_site: HubSite, built_site: Path
):
    """
    The link is the page's address on the site.
    """
    hub_page = TextFile(built_site / SiteFile.PAGE).read()
    assert f'href="{hub_site.recommendations_url}"' in hub_page


def test_a_build_without_a_policy_publishes_no_ranking(
    hub_site: HubSite, registry_remotes: Path, tmp_path: Path
):
    """
    Neither the file nor the page is written, and the hub links neither.
    """
    output = tmp_path / "site-without-ranking"
    HubSite(
        address=hub_site.address,
        pull_request_source=hub_site.pull_request_source,
        hub=hub_site.hub,
        publication_scope=EveryRepository(),
        remote_root=str(registry_remotes),
    ).build(output)
    written = {path.name for path in output.iterdir()}
    assert {SiteFile.RECOMMENDATIONS, SiteFile.RECOMMENDATIONS_PAGE} & written == set()
    assert SiteFile.RECOMMENDATIONS_PAGE not in TextFile(output / SiteFile.PAGE).read()
