"""
The shipping flows' examples.
"""

from __future__ import annotations

from basstler.flows.construct import FlowExample
from toy_shop.ordering import Mailbox, PlaceOrder, Pricing
from toy_shop.parcels import (
    FillTheVan,
    LabelParcel,
    PackParcels,
    ReturnParcel,
    SealByName,
    ShipParcel,
)

# %% examples


class TwoParcelsPacked(FlowExample[PackParcels]):
    """
    A book and a mug packed into one box.
    """

    def flow(self) -> PackParcels:
        return PackParcels()

    def run(self, flow: PackParcels) -> str:
        return flow.run(["book", "mug"])


class TwoParcelsLoaded(FlowExample[FillTheVan]):
    """
    Two parcels loaded into the van.
    """

    def flow(self) -> FillTheVan:
        return FillTheVan(waiting=["book", "mug"])

    def run(self, flow: FillTheVan) -> None:
        return flow.run()


class LightParcelLabelled(FlowExample[LabelParcel]):
    """
    A parcel too light for the heavy sticker.
    """

    def flow(self) -> LabelParcel:
        return LabelParcel()

    def run(self, flow: LabelParcel) -> str:
        return flow.run(500)


class ParcelShipped(FlowExample[ShipParcel]):
    """
    A mug shipped.
    """

    def flow(self) -> ShipParcel:
        return ShipParcel()

    def run(self, flow: ShipParcel) -> str:
        return flow.run("mug")


class DentedParcelReturned(FlowExample[ReturnParcel]):
    """
    A dented mug returned and refunded.
    """

    def flow(self) -> ReturnParcel:
        return ReturnParcel()

    def run(self, flow: ReturnParcel) -> str:
        return flow.run("dented mug")


class BoxSealedByName(FlowExample[SealByName]):
    """
    A box of three sealed.
    """

    def flow(self) -> SealByName:
        return SealByName()

    def run(self, flow: SealByName) -> str:
        return flow.run(3)


class ReceiptAnnounced(FlowExample[PlaceOrder]):
    """
    An apple bought, the receipt announced in words outside ASCII.
    """

    def flow(self) -> PlaceOrder:
        return PlaceOrder(pricing=Pricing(prices={"apple": 30}), mailbox=Mailbox())

    def run(self, flow: PlaceOrder) -> str | None:
        receipt = flow.run(["apple"])
        print("Bestellung bestätigt ✓")
        return receipt
