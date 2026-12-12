"""
The kiosk's tests, one of them the example its flow is traced from.
"""

from __future__ import annotations

from basstler.flows.construct import FlowExample
from kiosk.selling import Printer, SellTicket

# %% examples


class AdultTicketSold(FlowExample[SellTicket]):
    """
    A ticket sold to a visitor of thirty.
    """

    def build_flow(self) -> SellTicket:
        return SellTicket(printer=Printer())

    def run(self, flow: SellTicket) -> str:
        return flow.run(30)


# %% tests


def test_an_adult_pays_the_full_price():
    """
    A visitor of thirty pays ten euros.
    """
    example = AdultTicketSold()

    assert example.run(example.build_flow()) == "ticket for 10 euros"


def test_a_child_pays_less():
    """
    A visitor of eight pays five euros.
    """
    flow = SellTicket(printer=Printer())

    assert flow.run(8) == "ticket for 5 euros"
