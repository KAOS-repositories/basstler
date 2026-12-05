"""
Selling a ticket at the kiosk: the visitor's age sets the price and the ticket is
printed.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.flows.construct import Flow, step

# %% the kiosk's parts


class Tariff:
    """
    The prices the kiosk charges.
    """

    def price(self, age: int) -> int:
        """
        :return: The price for a visitor of *age*, in euros.
        """
        # checks the visitor is a child
        if age < 12:
            return 5
        return 10


class Printer:
    """
    Prints tickets.
    """

    def issue(self, text: str) -> str:
        """
        :return: The ticket's text.
        """
        return f"ticket for {text} euros"


# %% the flow


@dataclass
class SellTicket(Flow[int, str]):
    """
    Sell a ticket.

    The visitor's age sets the price, and a ticket for it is printed.
    """

    printer: Printer
    """
    Where tickets are printed.
    """

    def run(self, age: int, /) -> str:
        """
        :param age: The visitor's age
        :return: The ticket printed
        """
        price = self.price_the_ticket(age)
        return self.print_the_ticket(price)

    @step
    def price_the_ticket(self, age: int) -> int:
        """
        The visitor's age sets the price.
        """
        return Tariff().price(age)  # to look the price up

    @step
    def print_the_ticket(self, price: int) -> str:
        """
        A ticket for the price is printed.
        """
        return self.printer.issue(str(price))  # to hand the ticket over
