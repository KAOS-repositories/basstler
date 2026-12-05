"""
Restocking examples whose supplier, scale and ledger are stand-ins written outside the
toy shop's source root.
"""

from __future__ import annotations

from unittest.mock import Mock

from basstler.flows.construct import FlowExample
from toy_shop.restocking import RestockShelf, Supplier, boxes_for

# %% stand-ins


class TwelveApplesSupplier(Supplier):
    """
    A supplier that always delivers twelve apples, in boxes.
    """

    def deliver(self, article: str) -> int:
        return boxes_for(12) * 6


class ScaleWeighingNothing:
    """
    A scale that is no :class:`toy_shop.restocking.Supplier` or other toy shop part.
    """

    def weigh(self, article: str) -> int:
        """
        :return: Nothing, whatever is weighed.
        """
        return 0


# %% examples


class TwelveApplesRestocked(FlowExample[RestockShelf]):
    """
    Twelve apples delivered, weighed and written down.
    """

    def build_flow(self) -> RestockShelf:
        return RestockShelf(
            supplier=TwelveApplesSupplier(),
            scale=ScaleWeighingNothing(),
            ledger=Mock(),
        )

    def run(self, flow: RestockShelf) -> int:
        return flow.run("apple")
