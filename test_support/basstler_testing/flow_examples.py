"""
The toy shop's flow examples the flows tests trace and extract, and the fixture making
the toy shop importable.
"""

from __future__ import annotations

from enum import StrEnum

import pytest

from basstler_testing.constants.paths import FlowsSnippet

# %% the toy shop's examples


class ToyShopExample(StrEnum):
    """
    The toy shop's flow examples, as ``<module>:<class>``, each named by the directory
    its expected flow file is kept in.
    """

    THREE_ARTICLES_BOUGHT = "toy_shop.examples:ThreeArticlesBought"
    """
    Two apples and a pear bought: the basket is priced, paid for and receipted.
    """

    EMPTY_BASKET = "toy_shop.examples:EmptyBasket"
    """
    Nothing bought: the basket is priced and nothing more happens.
    """

    BASKET_NEVER_PLACED = "toy_shop.unfinished_examples:BasketNeverPlaced"
    """
    An example that never runs its flow.
    """


# %% fixtures


@pytest.fixture
def toy_shop_importable(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    The toy shop's source root on the import path, for tracing in this process.
    """
    monkeypatch.syspath_prepend(str(FlowsSnippet.TOY_SHOP_SOURCES))
