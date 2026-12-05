"""
A flow that takes its run from the flow it extends, changing only one step.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.flows.construct import Flow, step


@dataclass
class ShipOrder(Flow):
    """
    Ship an order.

    :input: An order
    :output: The courier's receipt
    """

    def run(self, order: str) -> str:
        self.pack(order)
        return self.hand_over(order)

    @step
    def pack(self, order: str) -> None:
        """
        The order is packed in a box.
        """

    @step
    def hand_over(self, order: str) -> str:
        """
        The box goes to the courier.
        """
        return f"handed over {order}"


@dataclass
class ShipExpressOrder(ShipOrder):
    """
    Ship an order the same day.

    :input: An order
    :output: The courier's receipt
    """

    @step
    def pack(self, order: str) -> None:
        """
        The order is packed in a padded box.
        """
