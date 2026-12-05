"""
The toy shop's flow examples the flows tests trace and extract, and the fixture making
the toy shop importable.
"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path

import pytest

from basstler_testing.constants.paths import FlowsSnippet

TOY_SHOP = "toy_shop"
"""
The toy shop's top-level package.
"""

TOY_SHOP_TESTS = "toy_shop_tests"
"""
The top-level package of the toy shop's examples outside its source root.
"""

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

    PLUMS_LOOKED_FOR = "toy_shop.examples:PlumsLookedFor"
    """
    A shelf counted more than once, from more than one place.
    """

    APPLES_REORDERED = "toy_shop.examples:ApplesReordered"
    """
    A step whose calls are decided as story and detail, inside decisions commented on
    and not.
    """

    BASKET_NEVER_PLACED = "toy_shop.unfinished_examples:BasketNeverPlaced"
    """
    An example that never runs its flow.
    """

    APPLES_REORDERED_BY_EXPRESS = (
        "toy_shop.unfinished_examples:ApplesReorderedByExpress"
    )
    """
    An example whose flow takes its run from a flow in another file.
    """


class ParcelExample(StrEnum):
    """
    The shipping flows' examples, as ``<module>:<class>``.
    """

    TWO_PARCELS_PACKED = "toy_shop.parcel_examples:TwoParcelsPacked"
    """
    A step called in a loop over the parcels.
    """

    TWO_PARCELS_LOADED = "toy_shop.parcel_examples:TwoParcelsLoaded"
    """
    A step called while a condition holds.
    """

    LIGHT_PARCEL_LABELLED = "toy_shop.parcel_examples:LightParcelLabelled"
    """
    A step behind a plain ``if`` that does not run.
    """

    PARCEL_SHIPPED = "toy_shop.parcel_examples:ParcelShipped"
    """
    A step called on what another step returns.
    """

    DENTED_PARCEL_RETURNED = "toy_shop.parcel_examples:DentedParcelReturned"
    """
    A condition that returns a list rather than a truth value.
    """

    BOX_SEALED_BY_NAME = "toy_shop.parcel_examples:BoxSealedByName"
    """
    A step the run calls without naming it in the source.
    """

    UNSEALED_PARCEL_CHECKED = "toy_shop.parcel_examples:UnsealedParcelChecked"
    """
    A negated condition that holds.
    """

    PARCEL_SORTED_FOR_POST = "toy_shop.parcel_examples:ParcelSortedForPost"
    """
    An ``if`` whose ``elif`` runs.
    """

    PARCEL_POSTED = "toy_shop.parcel_examples:ParcelPosted"
    """
    A run calling a function that is no step beside its steps.
    """

    RECEIPT_ANNOUNCED = "toy_shop.parcel_examples:ReceiptAnnounced"
    """
    An example printing words outside ASCII.
    """

    CLOSING_ANNOUNCED = "toy_shop.parcel_examples:ClosingAnnounced"
    """
    An example printing as its process ends.
    """


class StandInExample(StrEnum):
    """
    The toy shop's examples outside its source root, as ``<module>:<class>``.
    """

    TWELVE_APPLES_RESTOCKED = "toy_shop_tests.restocking_examples:TwelveApplesRestocked"
    """
    A supplier overridden, a scale duck-typed and a ledger mocked.
    """

    APPLES_ANNOUNCED = "toy_shop_tests.restocking_examples:ApplesAnnounced"
    """
    A module's function mocked.
    """


class KioskExample(StrEnum):
    """
    The kiosk's flow examples, as ``<module>:<class>`` below either copy of the
    project.
    """

    ADULT_TICKET_SOLD = "tests.test_selling:AdultTicketSold"
    """
    A ticket sold at the full price.
    """


# %% fixtures


@pytest.fixture
def toy_shop_importable(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """
    The toy shop's source root and examples on the import path, for tracing in this
    process; their modules are forgotten afterwards.
    """
    monkeypatch.syspath_prepend(str(FlowsSnippet.TOY_SHOP_SOURCES))
    monkeypatch.syspath_prepend(str(FlowsSnippet.TOY_SHOP_TESTS))
    yield
    for module in [
        name for name in sys.modules if name.split(".")[0] in (TOY_SHOP, TOY_SHOP_TESTS)
    ]:
        del sys.modules[module]


@pytest.fixture
def incomplete_kiosk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    A copy of the incomplete kiosk project, made the working directory.
    """
    project = tmp_path / "incomplete-kiosk"
    shutil.copytree(FlowsSnippet.INCOMPLETE_KIOSK, project)
    monkeypatch.chdir(project)
    return project


@pytest.fixture
def complete_kiosk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    A copy of the complete kiosk project, made the working directory.
    """
    project = tmp_path / "complete-kiosk"
    shutil.copytree(FlowsSnippet.COMPLETE_KIOSK, project)
    monkeypatch.chdir(project)
    return project
