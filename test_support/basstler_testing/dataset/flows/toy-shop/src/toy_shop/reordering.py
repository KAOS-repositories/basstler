"""
Reordering stock: what a shelf lacks is reserved at the warehouse, as much as it holds.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.flows.construct import Flow, step

# %% the shop's parts


@dataclass
class Warehouse:
    """
    Holds the stock the shop reorders from.
    """

    stock: dict[str, int]
    """
    How many of each article the warehouse holds.
    """

    held_back: tuple[str, ...] = ()
    """
    The articles the warehouse keeps for other shops.
    """

    def available(self, article: str) -> int:
        """
        :return: How many of *article* the warehouse holds.
        """
        return self.stock.get(article, 0)

    def reserve(self, article: str, amount: int) -> int:
        """
        :return: How many of *article* were reserved.
        """
        # checks the warehouse holds enough
        if amount > self.available(article):  # detail
            return self.shortfall(article, amount)  # to tell what is missing
        return self.confirmed(article, amount)

    def shortfall(self, article: str, amount: int) -> int:
        """
        :return: How many of *article* the warehouse lacks for *amount*.
        """
        return amount - self.stock.get(article, 0)

    def confirmed(self, article: str, amount: int) -> int:
        """
        :return: *amount*, once *article* is set aside.
        """
        self.stock[article] -= amount
        return amount


# %% the flow


@dataclass
class ReorderStock(Flow[str, int]):
    """
    Reorder one article.
    """

    warehouse: Warehouse
    """
    Where the article is reordered from.
    """

    def run(self, article: str, /) -> int:
        """
        :param article: The article to reorder
        :return: How many could not be reserved
        """
        return self.reorder(article)

    @step
    def reorder(self, article: str) -> int:
        """
        The article the shelf lacks is reserved at the warehouse.
        """
        wanted = self.planned(article)  # detail
        for held in self.warehouse.held_back:
            # skips what the warehouse keeps for other shops
            if held == article:
                return 0
        if wanted == 0:
            return 0
        return self.warehouse.reserve(article, wanted)  # to take what is there

    def planned(self, article: str) -> int:
        """
        :return: How many of *article* to order.
        """
        return self.warehouse.available(article) + 3  # to see what is left
