"""
The shipping flows' examples.
"""

from __future__ import annotations

import atexit

from basstler.flows.construct import FlowExample
from toy_shop.ordering import Mailbox, PlaceOrder, Pricing
from toy_shop.parcels import (
    CheckParcel,
    FillTheVan,
    LabelParcel,
    PackParcels,
    PostParcel,
    ReturnParcel,
    SealByName,
    ShipParcel,
    SortParcel,
)

# %% examples


class TwoParcelsPacked(FlowExample[PackParcels]):
    """
    A book and a mug packed into one box.
    """

    def build_flow(self) -> PackParcels:
        return PackParcels()

    def run(self, flow: PackParcels) -> str:
        return flow.run(["book", "mug"])


class TwoParcelsLoaded(FlowExample[FillTheVan]):
    """
    Two parcels loaded into the van.
    """

    def build_flow(self) -> FillTheVan:
        return FillTheVan(waiting=["book", "mug"])

    def run(self, flow: FillTheVan) -> None:
        return flow.run("Ana")


class LightParcelLabelled(FlowExample[LabelParcel]):
    """
    A parcel too light for the heavy sticker.
    """

    def build_flow(self) -> LabelParcel:
        return LabelParcel()

    def run(self, flow: LabelParcel) -> str:
        return flow.run(500)


class ParcelShipped(FlowExample[ShipParcel]):
    """
    A mug shipped.
    """

    def build_flow(self) -> ShipParcel:
        return ShipParcel()

    def run(self, flow: ShipParcel) -> str:
        return flow.run("mug")


class DentedParcelReturned(FlowExample[ReturnParcel]):
    """
    A dented mug returned and refunded.
    """

    def build_flow(self) -> ReturnParcel:
        return ReturnParcel()

    def run(self, flow: ReturnParcel) -> str:
        return flow.run("dented mug")


class BoxSealedByName(FlowExample[SealByName]):
    """
    A box of three sealed.
    """

    def build_flow(self) -> SealByName:
        return SealByName()

    def run(self, flow: SealByName) -> str:
        return flow.run(3)


class UnsealedParcelChecked(FlowExample[CheckParcel]):
    """
    A mug that is not sealed yet.
    """

    def build_flow(self) -> CheckParcel:
        return CheckParcel()

    def run(self, flow: CheckParcel) -> str:
        return flow.run("mug")


class ParcelSortedForPost(FlowExample[SortParcel]):
    """
    A parcel too light for freight and too heavy for a letter.
    """

    def build_flow(self) -> SortParcel:
        return SortParcel()

    def run(self, flow: SortParcel) -> str:
        return flow.run(500)


class ParcelPosted(FlowExample[PostParcel]):
    """
    A mug posted.
    """

    def build_flow(self) -> PostParcel:
        return PostParcel()

    def run(self, flow: PostParcel) -> str:
        return flow.run("mug")


class ReceiptAnnounced(FlowExample[PlaceOrder]):
    """
    An apple bought, the receipt announced in words outside ASCII.
    """

    def build_flow(self) -> PlaceOrder:
        return PlaceOrder(pricing=Pricing(prices={"apple": 30}), mailbox=Mailbox())

    def run(self, flow: PlaceOrder) -> str | None:
        receipt = flow.run(["apple"])
        print("Bestellung bestätigt ✓")
        return receipt


class ClosingAnnounced(FlowExample[PlaceOrder]):
    """
    An apple bought, the shop's closing announced as the process ends.
    """

    def build_flow(self) -> PlaceOrder:
        return PlaceOrder(pricing=Pricing(prices={"apple": 30}), mailbox=Mailbox())

    def run(self, flow: PlaceOrder) -> str | None:
        atexit.register(print, "The shop closes.")
        return flow.run(["apple"])
