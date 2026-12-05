"""
Shipping in a toy shop: flows whose runs loop, branch and nest their steps.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from basstler.flows.construct import Flow, condition, step

# %% a loop over a step


@dataclass
class PackParcels(Flow):
    """
    Pack an order's parcels.

    :input: An order's parcels
    :output: The sealed box's label
    """

    def run(self, parcels: list[str]) -> str:
        for parcel in parcels:
            self.wrap_the_parcel(parcel)
        return self.seal_the_box(len(parcels))

    @step
    def wrap_the_parcel(self, parcel: str) -> None:
        """
        Each parcel is wrapped.
        """

    @step
    def seal_the_box(self, count: int) -> str:
        """
        The box is sealed and labelled.
        """
        return f"{count} parcels"


@dataclass
class FillTheVan(Flow):
    """
    Fill the van with parcels.

    :input: The parcels waiting
    :output: The van, closed
    """

    waiting: list[str] = field(default_factory=list)
    """
    The parcels not loaded yet.
    """

    def run(self) -> None:
        while self.parcels_are_waiting():
            self.load_a_parcel()
        self.close_the_van()

    @condition
    def parcels_are_waiting(self) -> bool:
        """
        Whether a parcel still waits.
        """
        return bool(self.waiting)

    @step
    def load_a_parcel(self) -> None:
        """
        One parcel is loaded.
        """
        self.waiting.pop()

    @step
    def close_the_van(self) -> None:
        """
        The van is closed.
        """


# %% branches without a condition


@dataclass
class LabelParcel(Flow):
    """
    Label a parcel.

    :input: The parcel's weight, in grams
    :output: The parcel's label
    """

    def run(self, weight: int) -> str:
        if weight > 1000:
            self.add_the_heavy_sticker(weight)
        return self.print_the_label(weight)

    @step
    def add_the_heavy_sticker(self, weight: int) -> None:
        """
        A heavy parcel gets a sticker.
        """

    @step
    def print_the_label(self, weight: int) -> str:
        """
        The label names the weight.
        """
        return f"{weight} g"


# %% a step called inside another


@dataclass
class ShipParcel(Flow):
    """
    Ship a parcel.

    :input: A parcel
    :output: The courier's receipt
    """

    def run(self, parcel: str) -> str:
        return self.hand_over(self.weigh_the_parcel(parcel))

    @step
    def weigh_the_parcel(self, parcel: str) -> int:
        """
        The parcel is weighed.
        """
        return len(parcel)

    @step
    def hand_over(self, weight: int) -> str:
        """
        The parcel goes to the courier.
        """
        return f"handed over {weight}"


# %% a condition giving more than a truth value


@dataclass
class ReturnParcel(Flow):
    """
    Take a parcel back.

    :input: A returned parcel
    :output: What was done with it
    """

    def run(self, parcel: str) -> str:
        if self.damages_found(parcel):
            return self.refund(parcel)
        return self.restock(parcel)

    @condition
    def damages_found(self, parcel: str) -> list[str]:
        """
        The damages the parcel shows.
        """
        return [word for word in parcel.split() if word == "dented"]

    @step
    def refund(self, parcel: str) -> str:
        """
        The customer gets the money back.
        """
        if not parcel:
            # refuses a parcel with nothing in it
            raise ValueError(parcel)
        # books the refund
        return f"refunded {parcel}"

    @step
    def restock(self, parcel: str) -> str:
        """
        The parcel goes back on the shelf.
        """
        return f"restocked {parcel}"


# %% a step the source does not name


@dataclass
class SealByName(Flow):
    """
    Seal a box by the name of its step.

    :input: The number of parcels in the box
    :output: The sealed box's label
    """

    def run(self, count: int) -> str:
        step_name = "seal_the_box"
        return getattr(self, step_name)(count)

    @step
    def seal_the_box(self, count: int) -> str:
        """
        The box is sealed and labelled.
        """
        return f"{count} parcels"
