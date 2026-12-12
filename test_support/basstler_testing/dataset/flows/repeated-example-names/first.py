"""
A flow example extending a base example of the same name as a report's class elsewhere;
read, never imported.
"""

from __future__ import annotations

from basstler.flows.construct import FlowExample


class SellingExample(FlowExample["SellTicket"]):
    """
    What every selling example builds.
    """


class Sold(SellingExample):
    """
    A ticket sold.
    """
