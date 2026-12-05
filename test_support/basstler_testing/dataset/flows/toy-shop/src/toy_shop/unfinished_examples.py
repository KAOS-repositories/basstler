"""
A flow example that builds its flow but never runs it.
"""

from __future__ import annotations

from basstler.flows.construct import FlowExample
from toy_shop.ordering import Mailbox, PlaceOrder, Pricing


class BasketNeverPlaced(FlowExample[PlaceOrder]):
    """
    A basket built and left in the shop.
    """

    def build_flow(self) -> PlaceOrder:
        return PlaceOrder(pricing=Pricing(prices={}), mailbox=Mailbox())

    def run(self, flow: PlaceOrder) -> str | None:
        return None
