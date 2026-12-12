"""
Stocktaking: the articles on a shelf are counted, some more than once and from more than
one place.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.flows.construct import Flow, step

# %% the shop's parts


@dataclass
class Shelf:
    """
    A shelf holding some of each article.
    """

    articles: dict[str, int]
    """
    How many of each article the shelf holds.
    """

    label: str = "fruit"
    """
    What the shelf's sign says.
    """

    def __len__(self) -> int:
        return len(self.articles)

    @property
    def kinds(self) -> tuple[str, ...]:
        """
        The articles the shelf holds.
        """
        return tuple(self.articles)

    def sign(self) -> str:
        """
        :return: What the shelf's sign says.
        """
        return self.label

    def count(self, article: str) -> int:
        """
        :return: How many of *article* the shelf holds.
        """
        if article not in self.articles:
            return self.missing(article)
        return self.articles[article]

    def missing(self, article: str) -> int:
        """
        :return: Nothing, for an article the shelf does not hold.
        """
        return 0

    def total(self) -> int:
        """
        :return: How many articles the shelf holds.
        """
        return sum(self.count(article) for article in self.articles)


# %% the flow


@dataclass
class TakeStock(Flow[str, int]):
    """
    Take stock of one shelf.
    """

    shelf: Shelf
    """
    The shelf counted.
    """

    def run(self, article: str, /) -> int:
        """
        :param article: The article looked for
        :return: How many articles the shelf holds
        """
        return self.count_the_shelf(article)

    @step
    def count_the_shelf(self, article: str) -> int:
        """
        The shelf's articles are counted.
        """
        apples = self.shelf.count("apple")
        pears = self.shelf.count("pear")
        looked_for = self.shelf.count(article)
        kinds = len(self.shelf) + len(self.shelf.kinds)
        self.shelf.sign()
        return apples + pears + looked_for + kinds + self.shelf.total()
