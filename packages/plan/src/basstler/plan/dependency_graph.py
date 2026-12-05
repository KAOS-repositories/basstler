"""
The ``depends_on`` graph of a plan, in which a validation finds dependency cycles and an
item's dependents and longest chain of work are found.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from typing import Any

import rustworkx

from basstler.plan.dependencies import (
    DependencyReference,
    PlanDirectory,
    ResolvedDependency,
)
from basstler.plan.structure import Plan

# %% dependency cycles


@dataclass
class DependencyGraph:
    """
    The ``depends_on`` graph reachable from one plan's own items.

    Each node holds its key, written the way a manifest names it: a bare id for an item
    of that plan, ``<plan-id>/<item-id>`` for an item of another plan. Only what the
    plan can reach is walked, so a cycle wholly inside some other plan is that plan's
    own to report.
    """

    plan_id: Any
    """
    The validated plan's own id.
    """

    plan_directory: PlanDirectory | None = None
    """
    The plans a cross-plan reference resolves against.
    """

    graph: rustworkx.PyDiGraph = field(default_factory=rustworkx.PyDiGraph)
    """
    Every node reached so far, with an edge from each node to every entry it depends on.
    """

    node_indices_by_key: dict[str, int] = field(default_factory=dict)
    """
    Each node's index in :attr:`graph`, by its key.
    """

    walked_keys: set[str] = field(default_factory=set)
    """
    The keys of the nodes whose own edges are already recorded.
    """

    @classmethod
    def reachable_from(
        cls,
        plan_id: Any,
        references_by_identifier: dict[str, list[DependencyReference]],
        plan_directory: PlanDirectory | None,
    ) -> DependencyGraph:
        """
        Build the graph one plan's own items reach.

        :param plan_id: The validated plan's own id.
        :param references_by_identifier: Each of its items' parsed ``depends_on``.
        :param plan_directory: The plans a cross-plan reference resolves against.
        :return: The built graph.
        """
        graph = cls(plan_id=plan_id, plan_directory=plan_directory)
        for identifier, references in references_by_identifier.items():
            graph.add_node(identifier, None, references)
        return graph

    @classmethod
    def of_plan(cls, plan: Plan, plan_directory: PlanDirectory) -> DependencyGraph:
        """
        :param plan: A validated plan.
        :param plan_directory: The plans a cross-plan reference resolves against.
        :return: The graph the plan's items reach.
        """
        return cls.reachable_from(
            plan.id,
            {
                item.identifier: [
                    DependencyReference.from_text(entry) for entry in item.depends_on
                ]
                for item in plan.items
            },
            plan_directory,
        )

    def find_cycle(self) -> list[str] | None:
        """
        Find one cycle in this graph, if any exists.

        :return: The cycle's node keys in order, starting from its earliest reached node
            and repeating it at the end, or ``None`` if the graph is acyclic.
        """
        found = next(iter(rustworkx.simple_cycles(self.graph)), None)
        if found is None:
            return None
        cycle = list(found)
        start = cycle.index(min(cycle))
        node_indices = [*cycle[start:], *cycle[:start], cycle[start]]
        return [self.graph[node_index] for node_index in node_indices]

    def add_node(
        self,
        node_key: str,
        holding_plan_id: str | None,
        references: list[DependencyReference],
    ) -> None:
        """
        Record one node's edges, then walk the foreign items it names.

        :param node_key: This node's key in the graph.
        :param holding_plan_id: The plan whose manifest wrote *references*, or ``None``
            for the validated plan itself.
        :param references: That node's own parsed ``depends_on``.
        """
        if node_key in self.walked_keys:
            return
        self.walked_keys.add(node_key)
        node_index = self.index_of(node_key)
        for reference in references:
            target_index = self.index_of(self.key_of(reference, holding_plan_id))
            self.graph.add_edge(node_index, target_index, None)
        for reference in references:
            self._add_node_in_another_plan(reference, holding_plan_id)

    def index_of(self, node_key: str) -> int:
        """
        The index of one node in :attr:`graph`, adding the node when it is reached for
        the first time.

        :param node_key: The node's key.
        """
        if node_key not in self.node_indices_by_key:
            self.node_indices_by_key[node_key] = self.graph.add_node(node_key)
        return self.node_indices_by_key[node_key]

    def key_of(
        self, reference: DependencyReference, holding_plan_id: str | None
    ) -> str:
        """
        The graph key for one reference.

        :param reference: The reference to key.
        :param holding_plan_id: The plan whose manifest wrote it, or ``None`` for the
            validated plan itself.
        :return: A bare id for an item of the validated plan, the full ``<plan-
            id>/<item-id>`` reference otherwise.
        """
        target_plan_id = self._plan_holding(reference, holding_plan_id)
        if target_plan_id is None:
            return reference.item_identifier
        return DependencyReference(
            item_identifier=reference.item_identifier, plan_id=target_plan_id
        ).text

    def _add_node_in_another_plan(
        self, reference: DependencyReference, holding_plan_id: str | None
    ) -> None:
        """
        Walk one reference onwards, if it names an item of another plan.

        :param reference: One parsed ``depends_on`` entry.
        :param holding_plan_id: The plan whose manifest wrote it, or ``None`` for the
            validated plan itself.
        """
        if self.plan_directory is None:
            return
        target_plan_id = self._plan_holding(reference, holding_plan_id)
        if target_plan_id is None:
            return
        dependency = self.plan_directory.resolve(
            DependencyReference(
                item_identifier=reference.item_identifier, plan_id=target_plan_id
            )
        )
        if not isinstance(dependency, ResolvedDependency):
            return
        self.add_node(
            self.key_of(reference, holding_plan_id),
            target_plan_id,
            [
                DependencyReference.from_text(entry)
                for entry in dependency.item.depends_on
            ],
        )

    def _plan_holding(
        self, reference: DependencyReference, holding_plan_id: str | None
    ) -> str | None:
        """
        Which other plan holds the item one reference names.

        :param reference: The reference to place.
        :param holding_plan_id: The plan whose manifest wrote it, or ``None`` for the
            validated plan itself.
        :return: That plan's id, or ``None`` when the item belongs to the plan being
            validated.
        """
        target_plan_id = reference.plan_id or holding_plan_id
        if target_plan_id == self.plan_id:
            return None
        return target_plan_id

    def keys_at(self, node_indices: Iterable[int]) -> list[str]:
        """
        :param node_indices: Indices of nodes in :attr:`graph`.
        :return: Those nodes' keys, in the order the nodes were reached.
        """
        return [self.graph[node_index] for node_index in sorted(node_indices)]

    def dependents_of(self, node_key: str) -> list[str]:
        """
        :param node_key: A node of this graph.
        :return: The nodes whose own ``depends_on`` names it.
        """
        return self.keys_at(
            self.graph.predecessor_indices(self.node_indices_by_key[node_key])
        )

    def transitive_dependents_of(self, node_key: str) -> list[str]:
        """
        :param node_key: A node of this graph.
        :return: Every node that waits on it, directly or through another.
        """
        return self.keys_at(
            rustworkx.ancestors(self.graph, self.node_indices_by_key[node_key])
        )

    def restricted_to(self, node_keys: Collection[str]) -> DependencyGraph:
        """
        :param node_keys: Keys of nodes of this graph; a key it lacks is ignored.
        :return: The graph of only those nodes and the edges between them.
        """
        subgraph = self.graph.subgraph(
            [
                self.node_indices_by_key[node_key]
                for node_key in node_keys
                if node_key in self.node_indices_by_key
            ]
        )
        node_indices_by_key = {
            subgraph[node_index]: node_index for node_index in subgraph.node_indices()
        }
        return DependencyGraph(
            plan_id=self.plan_id,
            graph=subgraph,
            node_indices_by_key=node_indices_by_key,
            walked_keys=set(node_indices_by_key),
        )

    def longest_chain(self) -> list[str]:
        """
        The longest chain of nodes each depending on the one before it, in the order
        their work is done; this graph must have no cycle.
        """
        return [
            self.graph[node_index]
            for node_index in reversed(rustworkx.dag_longest_path(self.graph))
        ]

    def longest_chain_through(self, node_key: str) -> list[str]:
        """
        :param node_key: A node of this graph, which must have no cycle.
        :return: The longest chain of nodes each depending on the one before it that
            passes through the node, in the order their work is done.
        """
        node_index = self.node_indices_by_key[node_key]
        leading = self.restricted_to(
            [node_key, *self.keys_at(rustworkx.descendants(self.graph, node_index))]
        ).longest_chain()
        following = self.restricted_to(
            [node_key, *self.transitive_dependents_of(node_key)]
        ).longest_chain()
        return [*leading, *following[1:]]
