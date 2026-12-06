"""
Which items of a repository's plans wait on which: what an item's leverage is counted
from.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

import rustworkx

from basstler.plan.dependencies import (
    DependencyReference,
    DependencyResolver,
    ResolvedDependency,
)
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

    node_indices_by_reference: dict[str, int] = field(default_factory=dict)
    """
    Each node's index in :attr:`graph`, by its item's ``<plan-id>/<item-id>``.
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
        return sum(self.is_committed(self.graph[index]) for index in waiting)

    @staticmethod
    def is_committed(item: Item) -> bool:
        """
        :param item: A plan item holding its live state.
        :return: Whether it is work still to be done: neither landed nor set aside.
        """
        return not item.is_effectively_done() and item.status is not ItemStatus.DEFERRED

    def _add_dependencies_of(self, item: Item, resolver: DependencyResolver) -> None:
        """
        Record an edge from one item to each item its ``depends_on`` resolves to.
        """
        item_index = self._node_index_of(resolver.plan, item)
        for dependency in resolver.dependencies_of(item):
            if not isinstance(dependency, ResolvedDependency):
                continue
            self.graph.add_edge(
                item_index, self._node_index_of(dependency.plan, dependency.item), None
            )

    def _node_index_of(self, plan: Plan, item: Item) -> int:
        """
        :return: The index of the item's node, added when the item is new to the graph.
        """
        reference = DependencyReference(item.identifier, plan.id).text
        if reference not in self.node_indices_by_reference:
            self.node_indices_by_reference[reference] = self.graph.add_node(item)
        return self.node_indices_by_reference[reference]
