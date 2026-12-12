"""
Flow examples sharing a base example, beside a class that is no example; read, never
imported.
"""

from __future__ import annotations

from basstler.flows.construct import FlowExample


class SellingExample(FlowExample["SellTicket"]):
    """
    What every selling example builds.
    """


class ChildTicketSold(SellingExample):
    """
    A ticket sold to a child.
    """


class AdultTicketSold(SellingExample):
    """
    A ticket sold to an adult.
    """


class TicketPrinter:
    """
    No example.
    """
