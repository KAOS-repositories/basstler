"""
Restocking a shelf: the supplier's delivery is weighed and written in the ledger.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from basstler.flows.construct import Flow, step

# %% the shop's parts


class Supplier:
    """
    Delivers the articles the shop orders.
    """

    def deliver(self, article: str) -> int:
        """
        :return: How many of *article* arrived.
        """
        raise NotImplementedError(article)


def announce(article: str) -> None:
    """
    Tell the staff *article* arrived.
    """
    raise NotImplementedError(article)


def boxes_for(amount: int) -> int:
    """
    :return: How many boxes of ten *amount* articles fill.
    """
    return -(-amount // 10)


# %% the flow


@dataclass
class RestockShelf(Flow[str, int]):
    """
    Restock one shelf.
    """

    supplier: Supplier
    """
    Who delivers the articles.
    """

    scale: Any
    """
    Anything that can weigh an article.
    """

    ledger: Any
    """
    Where the stock is written down.
    """

    def run(self, article: str, /) -> int:
        """
        :param article: The article to restock
        :return: How many arrived
        """
        delivered = self.take_the_delivery(article)
        self.write_it_down(article, delivered)
        return delivered

    @step
    def take_the_delivery(self, article: str) -> int:
        """
        The supplier delivers the article and it is weighed.
        """
        delivered = self.supplier.deliver(article)  # to receive the articles
        self.scale.weigh(article)  # to check the weight
        return delivered

    @step
    def write_it_down(self, article: str, delivered: int) -> None:
        """
        The delivery is written in the ledger.
        """
        self.ledger.record(article, delivered)  # to keep the stock


@dataclass
class AnnounceArrival(Flow[str, str]):
    """
    Announce an article's arrival.
    """

    def run(self, article: str, /) -> str:
        """
        :param article: The article that arrived
        :return: The article announced
        """
        self.tell_the_staff(article)
        return article

    @step
    def tell_the_staff(self, article: str) -> None:
        """
        The staff hear the article arrived.
        """
        announce(article)  # to let the staff know
