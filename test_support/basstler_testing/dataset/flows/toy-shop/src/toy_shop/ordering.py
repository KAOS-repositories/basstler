"""
Ordering in a toy shop: a customer's basket is priced, paid for and receipted.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from basstler.class_property import classproperty
from basstler.flows.construct import Flow, condition, step

# %% the shop's parts


@dataclass
class Pricing:
    """
    Knows the price of every article the shop sells.
    """

    prices: dict[str, int]
    """
    Each article's price, in cents.
    """

    def price_of(self, article: str) -> int:
        """
        :return: The article's price, in cents.
        """
        return self.prices[article]

    def total_of(self, basket: list[str]) -> int:
        """
        :return: the basket's total, in cents
        """
        total = 0
        for article in basket:
            total += self.price_of(article)  # to add the article's price
        return total


@dataclass
class Mailbox:
    """
    Sends receipts to customers.
    """

    sent: list[str] = field(default_factory=list)
    """
    The receipts sent so far.
    """

    def send(self, receipt: str) -> None:
        """
        Send one receipt.
        """
        self.sent.append(receipt)


# %% the flow


@dataclass
class PlaceOrder(Flow[list[str], str | None]):
    """
    Place a customer's order.

    The basket is priced, nothing more happens when it is empty, and otherwise the
    payment is taken and the receipt sent.
    """

    pricing: Pricing
    """
    The shop's prices.
    """

    mailbox: Mailbox
    """
    Where receipts are sent.
    """

    @classproperty
    def trigger(cls) -> str | None:
        """
        Run from the command line.
        """
        return "python -m toy_shop.ordering <basket>"

    @classproperty
    def tags(cls) -> tuple[str, ...]:
        """
        The shop's orders.
        """
        return ("shop", "orders")

    def run(self, basket: list[str], /) -> str | None:
        """
        :param basket: A customer's basket of articles
        :return: The receipt sent to the customer
        """
        total = self.price_the_basket(basket)  # to know what the customer owes
        if self.basket_is_empty(basket):
            return None
        self.take_the_payment(total)
        return self.send_the_receipt(total)

    @step
    def price_the_basket(self, basket: list[str]) -> int:
        """
        Every article in the basket is priced and the prices added up.
        """
        # to add up the articles' prices
        return self.pricing.total_of(basket)

    @condition
    def basket_is_empty(self, basket: list[str]) -> bool:
        """
        Whether the basket holds no article.
        """
        return not basket

    @step
    def take_the_payment(self, total: int) -> None:
        """
        The customer pays the total.

        A total of nothing is refused.
        """
        # checks the total is more than nothing
        if total <= 0:
            raise ValueError(total)

    @step
    def send_the_receipt(self, total: int) -> str:
        """
        A receipt naming the total is sent to the customer.
        """
        receipt = f"Paid {total} cents"
        self.mailbox.send(receipt)  # to hand the receipt to the customer
        return receipt
