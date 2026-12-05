"""
The ``basstler info`` command: what one plan item is about - the problem it fixes or the
feature it adds, never how - where it sits in its plan, and how much waits on it.

Reads the plan off the freshly fetched personal-notes branch; nothing is read from
GitHub, so an item counts as done only once its plan says so.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter

from basstler.command_line import plan_item_selection
from basstler.exit_codes import ExitCode
from basstler.plan.checked_out_plan import CheckedOutPlan
from basstler.plan.dependencies import (
    Dependency,
    DependencyReference,
    DependencyResolver,
    PlanDirectory,
)
from basstler.plan.dependency_graph import DependencyGraph
from basstler.plan.item_brief import ItemByBranch, ItemByIdentifier, ItemSelection
from basstler.plan.structure import Item, Plan, Track, Wave
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

# %% what is printed


class ItemInfoHeading(StrEnum):
    """
    The headings the description is divided under.
    """

    SUMMARY = "Summary"
    """
    The problem in one paragraph, and how much waits on the item.
    """

    DETAILS = "Details"
    """
    Everything below the summary.
    """

    PROBLEM = "Problem"
    """
    The item's whole problem.
    """

    PLACE_IN_PLAN = "Place in the plan"
    """
    The item's wave and track, what it builds on and what needs it.
    """

    IMPORTANCE = "Importance"
    """
    What waits on the item, and the longest chain of work it lies on.
    """


class ItemInfoLabel(StrEnum):
    """
    The labels the lines of the details start with.
    """

    BUILDS_ON = "Builds on"
    """
    The items the item depends on.
    """

    NEEDED_BY = "Needed by"
    """
    The items of the plan that depend on the item.
    """

    NEEDED_BY_OTHER_PLANS = "Needed by other plans"
    """
    The items of other plans that depend on the item.
    """

    WAITING = "Waiting on it"
    """
    The plan's unfinished items that wait on the item, directly or through another.
    """

    LONGEST_CHAIN = "Longest chain of work through it"
    """
    The longest chain of unfinished items, each depending on the one before, that the
    item lies on.
    """


INDENT = "  "
"""
The indentation each heading nests its content by.
"""

MISSING_PROBLEM = (
    "No problem is recorded for this item: set its problem in the plan's plan.yaml."
)
"""
What a reader is told in place of the problem of an item that records none.
"""

CHAIN_LINK = " -> "
"""
What separates two items of a chain, each depending on the one before.
"""

# %% the description


@dataclass(frozen=True)
class ItemInfo:
    """
    What one plan item is about and how it fits into its plan.
    """

    plan: Plan
    """
    The plan holding the item.
    """

    item: Item
    """
    The described item.
    """

    dependency_graph: DependencyGraph
    """
    The ``depends_on`` graph the plan's items reach.
    """

    dependencies: list[Dependency]
    """
    The items the item depends on, in the order its ``depends_on`` names them.
    """

    dependents: list[Dependency]
    """
    The items whose ``depends_on`` names the item: the plan's own, then other plans'.
    """

    @classmethod
    def read(
        cls, project_root: Path, plan_identifier: str, selection: ItemSelection
    ) -> ItemInfo:
        """
        :param project_root: The repository whose notes branch holds the plan.
        :param plan_identifier: The plan's id.
        :param selection: Which item to describe.
        :raises UnknownPlanError: If the notes branch has no such plan.
        :raises ItemNotTrackedError: If the plan has no such item.
        :raises PlanValidationError: If the manifest breaks a rule.
        :return: The description of the item.
        """
        with CheckedOutPlan.open(project_root, plan_identifier) as checked_out:
            return cls.of_item(
                checked_out.plan,
                selection.select(checked_out.manifest).identifier,
                checked_out.plan_directory,
            )

    @classmethod
    def of_item(
        cls, plan: Plan, item_identifier: str, plan_directory: PlanDirectory
    ) -> ItemInfo:
        """
        :param plan: A validated plan.
        :param item_identifier: The id of the item of the plan to describe.
        :param plan_directory: Every plan, which the item's cross-plan dependencies and
            dependents are read from.
        :return: The description of the item.
        """
        item = plan.items_by_identifier[item_identifier]
        resolver = DependencyResolver(plan, plan_directory)
        dependency_graph = DependencyGraph.of_plan(plan, plan_directory)
        dependent_references = [
            *(
                identifier
                for identifier in dependency_graph.dependents_of(item_identifier)
                if identifier in plan.items_by_identifier
            ),
            *plan_directory.items_naming(
                DependencyReference(item_identifier, plan.id).text
            ),
        ]
        return cls(
            plan=plan,
            item=item,
            dependency_graph=dependency_graph,
            dependencies=resolver.dependencies_of(item),
            dependents=[
                resolver.resolve(reference) for reference in dependent_references
            ],
        )

    @property
    def track(self) -> Track:
        """
        The track the item belongs to.
        """
        return next(track for track in self.plan.tracks if track.id == self.item.track)

    @property
    def wave(self) -> Wave:
        """
        The wave the item's track belongs to.
        """
        return next(wave for wave in self.plan.waves if wave.id == self.track.wave)

    @cached_property
    def remaining_work(self) -> DependencyGraph:
        """
        The graph of the plan's own unfinished items alone.
        """
        return self.dependency_graph.restricted_to(
            [
                item.identifier
                for item in self.plan.items
                if not item.is_effectively_done()
            ]
        )

    @property
    def waiting_identifiers(self) -> list[str]:
        """
        The plan's unfinished items that wait on the item, directly or through another;
        none once the item is done.
        """
        if self.item.is_effectively_done():
            return []
        return self.remaining_work.transitive_dependents_of(self.item.identifier)

    @property
    def chain_through_item(self) -> list[str]:
        """
        The longest chain of the plan's unfinished items through the item, in the order
        their work is done; empty once the item is done.
        """
        if self.item.is_effectively_done():
            return []
        return self.remaining_work.longest_chain_through(self.item.identifier)

    @property
    def is_on_longest_chain(self) -> bool:
        """
        Whether no chain of the plan's unfinished items is longer than the one through
        the item.
        """
        return len(self.chain_through_item) == len(self.remaining_work.longest_chain())

    @property
    def other_unfinished_count(self) -> int:
        """
        How many of the plan's unfinished items are not the item itself.
        """
        return len(self.remaining_work.node_indices_by_key) - (
            0 if self.item.is_effectively_done() else 1
        )

    @property
    def importance(self) -> str:
        """
        How much of the plan waits on the item, in one sentence.
        """
        if self.item.is_effectively_done():
            return "It is done, so nothing in the plan waits on it any more."
        waiting = (
            f"{len(self.waiting_identifiers)} of the plan's "
            f"{self.other_unfinished_count} other unfinished items wait on it"
            if self.waiting_identifiers
            else "Nothing else in the plan waits on it"
        )
        if not self.is_on_longest_chain:
            return f"{waiting}."
        return f"{waiting}, and it lies on the plan's longest remaining chain of work."

    @property
    def summary(self) -> str:
        """
        The first paragraph of the item's problem, or what to do when it has none.
        """
        paragraphs = self.item.problem_paragraphs
        if not paragraphs:
            return MISSING_PROBLEM
        return paragraphs[0]

    def render(self) -> str:
        """
        :return: The description: a header line, the summary, then the details.
        """
        details = "\n".join(
            [
                self.section(
                    ItemInfoHeading.PROBLEM,
                    self.item.problem_paragraphs or [MISSING_PROBLEM],
                ),
                self.section(ItemInfoHeading.PLACE_IN_PLAN, self.place_in_plan),
                self.section(ItemInfoHeading.IMPORTANCE, self.importance_details),
            ]
        )
        return "\n".join(
            [
                self.header,
                "",
                self.section(ItemInfoHeading.SUMMARY, [self.summary, self.importance]),
                "",
                f"{ItemInfoHeading.DETAILS}\n{textwrap.indent(details, INDENT)}",
            ]
        )

    @property
    def header(self) -> str:
        """
        The item's title, followed by its reference, status and kind.
        """
        facts = [
            DependencyReference(self.item.identifier, self.plan.id).text,
            self.item.status.value,
            *([self.item.kind.value] if self.item.kind else []),
        ]
        return f"{self.item.title} ({', '.join(facts)})"

    @property
    def place_in_plan(self) -> list[str]:
        """
        The lines placing the item among its wave, its track and the items around it.
        """
        own_dependents = [
            dependent
            for dependent in self.dependents
            if not dependent.is_in_another_plan
        ]
        other_plans_dependents = [
            dependent for dependent in self.dependents if dependent.is_in_another_plan
        ]
        wave_position = self.plan.waves.index(self.wave) + 1
        return [
            f"Wave {wave_position} of {len(self.plan.waves)}: {self.wave.name}; "
            f"track {self.track.name}",
            *self.labelled(ItemInfoLabel.BUILDS_ON, self.dependencies),
            *self.labelled(ItemInfoLabel.NEEDED_BY, own_dependents),
            *(
                self.labelled(
                    ItemInfoLabel.NEEDED_BY_OTHER_PLANS, other_plans_dependents
                )
                if other_plans_dependents
                else []
            ),
        ]

    @property
    def importance_details(self) -> list[str]:
        """
        The lines naming what waits on the item and the chain of work it lies on.
        """
        if self.item.is_effectively_done():
            return [self.importance]
        longest = len(self.remaining_work.longest_chain())
        return [
            f"{ItemInfoLabel.WAITING}: {', '.join(self.waiting_identifiers) or 'nothing'}",
            f"{ItemInfoLabel.LONGEST_CHAIN}: {CHAIN_LINK.join(self.chain_through_item)} "
            f"({len(self.chain_through_item)} items; the plan's longest has {longest})",
        ]

    @staticmethod
    def labelled(label: ItemInfoLabel, related: list[Dependency]) -> list[str]:
        """
        :param label: What the related items are to the described one.
        :param related: The related items.
        :return: The label, then one indented line naming each related item with its
            title and status.
        """
        if not related:
            return [f"{label}: nothing"]
        return [
            f"{label}:",
            *(
                f"{INDENT}{dependency.reference.text} - {dependency.title} "
                f"({dependency.status.value})"
                if dependency.status is not None
                else f"{INDENT}{dependency.reference.text} (not found)"
                for dependency in related
            ),
        ]

    @staticmethod
    def section(heading: ItemInfoHeading, lines: list[str]) -> str:
        """
        :param heading: The section's heading.
        :param lines: The section's lines.
        :return: The heading, with the lines indented beneath it.
        """
        return "\n".join([heading.value, *(f"{INDENT}{line}" for line in lines)])


# %% command line


class ItemInfoExitCode(ExitCode):
    """
    What the ``basstler info`` command's exit status tells its caller.
    """

    SUCCESS = 0
    """
    The item was described.
    """


class ItemInfoOption(StrEnum):
    """
    The options the command takes.
    """

    BRANCH = "--branch"
    """
    The item's branch, in place of its id.
    """


info_app = App(
    name="info",
    help="Describe what one plan item is about and how it fits into its plan.",
)
"""
The ``info`` command.
"""


@info_app.default
def show_item_info(
    plan_identifier: str,
    item_identifier: Annotated[str | None, Parameter(group=plan_item_selection)] = None,
    *,
    branch: Annotated[
        str | None, Parameter(name=ItemInfoOption.BRANCH, group=plan_item_selection)
    ] = None,
) -> ItemInfoExitCode:
    """
    Print what one plan item is about: a summary, then the whole problem, the item's
    place in the plan and how much waits on it.

    :param plan_identifier: The plan's id.
    :param item_identifier: The item's id.
    :param branch: The item's branch, in place of its id.
    """
    selection = (
        ItemByBranch(branch)
        if branch is not None
        else ItemByIdentifier(item_identifier)
    )
    logger.info(ItemInfo.read(Path.cwd(), plan_identifier, selection).render())
    return ItemInfoExitCode.SUCCESS
