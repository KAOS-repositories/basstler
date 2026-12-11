"""
Which items of a repository's plans wait on which: what an item's leverage is counted
from.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

import rustworkx

from basstler.plan.dependencies import DependencyResolver, ItemReference
from basstler.plan.model import ItemStatus
from basstler.plan.structure import Item, Plan

# %% the dependents of an item


@dataclass
class DependentItems:
    """
    The ``depends_on`` graph over every plan of one repository, read from the side of
    the item depended on.
    """

    graph: rustworkx.PyDiGraph = field(default_factory=rustworkx.PyDiGraph)
    """
    Each item as a node holding it, with an edge from an item to each item it depends
    on.
    """

    node_indices_by_reference: dict[ItemReference, int] = field(default_factory=dict)
    """
    Each node's index in :attr:`graph`, by the reference naming its item and plan.
    """

    @classmethod
    def from_plans(cls, plans: Iterable[DependencyResolver]) -> DependentItems:
        """
        :param plans: Each plan of one repository with its dependencies resolved, its
            items holding their live state.
        :return: The graph over all of their items.
        """
        dependents = cls()
        plans = tuple(plans)
        for resolver in plans:
            for item in resolver.plan.items:
                dependents._node_index_of(resolver.plan, item)
        for resolver in plans:
            for item in resolver.plan.items:
                dependents._add_dependencies_of(item, resolver)
        return dependents

    def count_committed_items_waiting_on(self, plan: Plan, item: Item) -> int:
        """
        :param plan: The plan holding the item.
        :param item: An item of a plan the graph was built from.
        :return: How many items still to be done depend on it, directly or through
            other items.
        """
        waiting = rustworkx.ancestors(self.graph, self._node_index_of(plan, item))
        return sum(
            not self.graph[index].is_effectively_done()
            and self.graph[index].status is not ItemStatus.DEFERRED
            for index in waiting
        )

    def _add_dependencies_of(self, item: Item, resolver: DependencyResolver) -> None:
        """
        Record an edge from one item to each item its ``depends_on`` names, every item
        of a plan it depends on as a whole included.

        :param item: An item whose node the graph holds.
        :param resolver: The item's plan with its dependencies resolved.
        """
        item_index = self._node_index_of(resolver.plan, item)
        for dependency in resolver.dependencies_of(item):
            for item_dependency in dependency.item_dependencies:
                depended_on_index = self._node_index_of(
                    item_dependency.plan, item_dependency.item
                )
                self.graph.add_edge(item_index, depended_on_index, None)

    def _node_index_of(self, plan: Plan, item: Item) -> int:
        """
        :param plan: The plan holding the item.
        :param item: An item of that plan.
        :return: The index of the item's node, added when the item is new to the graph.
        """
        reference = ItemReference(item_identifier=item.identifier, plan_id=plan.id)
        if reference not in self.node_indices_by_reference:
            self.node_indices_by_reference[reference] = self.graph.add_node(item)
        return self.node_indices_by_reference[reference]
