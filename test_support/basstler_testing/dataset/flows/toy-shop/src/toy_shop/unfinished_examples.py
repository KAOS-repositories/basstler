"""
Flow examples whose flow cannot be traced: one never runs it, one takes its run from a
flow in another file.
"""

from __future__ import annotations

from basstler.flows.construct import FlowExample
from toy_shop.ordering import Mailbox, PlaceOrder, Pricing
from toy_shop.reordering import ReorderStock, Warehouse


class BasketNeverPlaced(FlowExample[PlaceOrder]):
    """
    A basket built and left in the shop.
    """

    def build_flow(self) -> PlaceOrder:
        return PlaceOrder(pricing=Pricing(prices={}), mailbox=Mailbox())

    def run(self, flow: PlaceOrder) -> str | None:
        return None


class ReorderByExpress(ReorderStock):
    """
    Reorder one article for delivery by express.
    """


class ApplesReorderedByExpress(FlowExample[ReorderByExpress]):
    """
    Apples reordered for delivery by express.
    """

    def build_flow(self) -> ReorderByExpress:
        return ReorderByExpress(warehouse=Warehouse(stock={"apple": 10}))

    def run(self, flow: ReorderByExpress) -> int:
        return flow.run("apple")
