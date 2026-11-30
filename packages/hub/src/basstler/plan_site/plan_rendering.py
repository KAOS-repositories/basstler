"""
What every rendering of one plan with its live pull request state starts from: the plan,
its dependencies, each item's card and the waves the cards sit in.
"""

from __future__ import annotations

from abc import ABC
from collections.abc import Callable
from dataclasses import dataclass, field

from basstler.github.pull_request_state import LivePullRequests
from basstler.plan.dependencies import DependencyResolver, PlanDirectory
from basstler.plan.structure import Item, Plan
from basstler.plan_site.cards import ItemCard, TrackSection, WaveSection
from basstler.plan_site.item_classifier import ItemClassifier

# %% a plan with its live state


@dataclass(kw_only=True)
class PlanRendering(ABC):
    """
    A rendering of one plan whose items are classified by their live pull request state,
    laid out as waves of tracks.
    """

    plan: Plan
    """
    The plan being rendered.
    """

    live_pull_requests: LivePullRequests
    """
    What was read of every repository referenced by the plan's items.
    """

    plan_directory: PlanDirectory | None = None
    """
    The other plans this plan's ``depends_on`` entries may name, if any were loaded.
    """

    locate_plan_page: Callable[[str], str] | None = None
    """
    Where another plan's page is published, given its id, or ``None`` when plan pages
    have no known address.
    """

    dependencies: DependencyResolver = field(init=False)
    """
    The resolver every reader of the plan's ``depends_on`` entries goes through.
    """

    def __post_init__(self) -> None:
        """
        Resolve the plan's dependencies against :attr:`plan_directory`.
        """
        self.dependencies = DependencyResolver(
            plan=self.plan, plan_directory=self.plan_directory
        )

    def classify_items(self) -> dict[str, ItemCard]:
        """
        Fill in every item's live state in place.

        :return: Each item's card, by item id.
        """
        return ItemClassifier(
            plan=self.plan,
            live_pull_requests=self.live_pull_requests,
            dependencies=self.dependencies,
            locate_plan_page=self.locate_plan_page,
        ).classify()

    def wave_sections(self) -> list[WaveSection]:
        """
        :return: One section per wave, each holding its tracks and their items.
        """
        items_by_track: dict[str, list[Item]] = {}
        for item in self.plan.items:
            items_by_track.setdefault(item.track, []).append(item)
        return [
            WaveSection(
                wave=wave,
                tracks=[
                    TrackSection.of_track(track, items_by_track.get(track.id, []))
                    for track in self.plan.tracks
                    if track.wave == wave.id
                ],
            )
            for wave in self.plan.waves
        ]
