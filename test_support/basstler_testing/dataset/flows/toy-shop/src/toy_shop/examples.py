"""
The toy shop's flow examples, which are both its tests and the runs it is traced from.
"""

from __future__ import annotations

from basstler.flows.construct import FlowExample
from toy_shop.ordering import Mailbox, PlaceOrder, Pricing
from toy_shop.reordering import ReorderStock, Warehouse
from toy_shop.stocktaking import Shelf, TakeStock

# %% examples


class ThreeArticlesBought(FlowExample[PlaceOrder]):
    """
    A basket of two apples and a pear.
    """

    def build_flow(self) -> PlaceOrder:
        return PlaceOrder(
            pricing=Pricing(prices={"apple": 30, "pear": 45}), mailbox=Mailbox()
        )

    def run(self, flow: PlaceOrder) -> str | None:
        return flow.run(["apple", "apple", "pear"])


class EmptyBasket(FlowExample[PlaceOrder]):
    """
    A basket holding no article.
    """

    def build_flow(self) -> PlaceOrder:
        return PlaceOrder(pricing=Pricing(prices={}), mailbox=Mailbox())

    def run(self, flow: PlaceOrder) -> str | None:
        return flow.run([])


class PlumsLookedFor(FlowExample[TakeStock]):
    """
    A shelf of apples and pears, where plums are looked for.
    """

    def build_flow(self) -> TakeStock:
        return TakeStock(shelf=Shelf(articles={"apple": 4, "pear": 2}))

    def run(self, flow: TakeStock) -> int:
        return flow.run("plum")


class ApplesReordered(FlowExample[ReorderStock]):
    """
    Apples reordered from a warehouse that holds fewer than are wanted.
    """

    def build_flow(self) -> ReorderStock:
        return ReorderStock(warehouse=Warehouse(stock={"apple": 10}))

    def run(self, flow: ReorderStock) -> int:
        return flow.run("apple")
