"""
Render one plan's page on the plan site: its waves as columns of item cards, with the
next steps its live pull-request state calls for.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from basstler.class_property import classproperty
from basstler.github.repository import GitHubAddress, Repository
from basstler.plan_site.locations import SiteTemplate
from basstler.plan.model import ItemStatus
from basstler.plan.model_alias import ModelAlias
from basstler.plan.repository_rules import RepositoryRules
from basstler.plan_site.cards import ItemCard
from basstler.plan_site.handover_button import HandoverButton
from basstler.plan_site.plan_overview import NextSteps, PlanOverview
from basstler.plan_site.plan_page_header import PlanPageHeader
from basstler.plan_site.plan_page_vocabulary import PlanPageVocabulary
from basstler.plan_site.plan_rendering import PlanRendering
from basstler.render_common import TemplatePage, render_markdown_to_html

# %% the rendered page


@dataclass
class RenderedPlanPage:
    """
    What rendering one plan's page produces.
    """

    html: str
    """
    The page.
    """

    overview: PlanOverview
    """
    The plan's state the page was rendered from.
    """

    cards_by_identifier: Mapping[str, ItemCard]
    """
    The card the page shows for each item, by item id.
    """

    handover_button: HandoverButton
    """
    The button copying the command that offers the plan to another person.
    """


# %% the plan page


@dataclass(kw_only=True)
class PlanPage(PlanRendering, TemplatePage):
    """
    A plan's page on the site: one column per wave, each item a card with its status,
    pull request, CI, assignee and dependency chips, plus the plan's next steps.

    In the browser, the page reads every pull request's state from GitHub, shows it
    live, and shows the items no draft holds back any longer as startable.
    """

    stylesheet_url: str
    """
    The address of the site's stylesheet.
    """

    api_root: str = GitHubAddress.API
    """
    Where the page's script reads GitHub's REST API.
    """

    roadmap_text: str
    """
    The plan's ``roadmap.md`` narrative content.
    """

    repository_rules: RepositoryRules = field(default_factory=RepositoryRules)
    """
    The rules every plan of the repository follows.
    """

    header: PlanPageHeader = field(default_factory=PlanPageHeader)
    """
    The links and dates the top of the page shows.
    """

    @classproperty
    def template(cls) -> str:
        return SiteTemplate.PLAN.name

    def render(self) -> RenderedPlanPage:
        """
        :return: The rendered page, and the plan's state it shows.
        """
        cards_by_identifier = self.classify_items()
        next_steps = NextSteps.of_plan(self.plan, self.dependencies)
        overview = PlanOverview.of_plan(self.plan, next_steps)
        handover_button = HandoverButton(
            plan_identifiers=(
                self.plan.id,
                *self.dependencies.collect_plans_depended_on(),
            ),
            plan_repository=Repository.parse(self.plan.default_repository),
        )
        html = self.render_template(
            stylesheet_url=self.stylesheet_url,
            script_template=SiteTemplate.PLAN_SCRIPT.name,
            live_state_script_template=SiteTemplate.LIVE_STATE_SCRIPT.name,
            recheck_script_template=SiteTemplate.PLAN_PULL_REQUEST_RECHECK_SCRIPT.name,
            vocabulary=PlanPageVocabulary(self.api_root),
            plan=self.plan,
            header=self.header,
            item_statuses=list(ItemStatus),
            status_counts=overview.status_counts,
            drift_items=self.plan.drifted_items,
            ready_to_start=next_steps.ready_to_start,
            blocker_maybe_cleared=next_steps.blocker_maybe_cleared,
            ready_to_review=next_steps.ready_to_review,
            roadmap_html=render_markdown_to_html(self.roadmap_text),
            repository_rules=self.repository_rules.rules,
            waves=self.wave_sections(),
            cards_by_identifier=cards_by_identifier,
            available_models=list(ModelAlias),
            handover_button=handover_button,
        )
        return RenderedPlanPage(
            html=html,
            overview=overview,
            cards_by_identifier=cards_by_identifier,
            handover_button=handover_button,
        )
