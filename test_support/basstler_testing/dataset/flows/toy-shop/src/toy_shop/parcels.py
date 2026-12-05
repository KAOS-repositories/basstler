"""
Shipping in a toy shop: flows whose runs loop, branch and nest their steps.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from basstler.flows.construct import Flow, condition, step

HEAVY_GRAMS = 1000
"""
The weight from which a parcel counts as heavy, in grams.
"""

# %% a loop over a step


@dataclass
class PackParcels(Flow[list[str], str]):
    """
    Pack an order's parcels.
    """

    def run(self, parcels: list[str], /) -> str:
        """
        :param parcels: An order's parcels
        :return: The sealed box's label
        """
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
class FillTheVan(Flow[str, None]):
    """
    Fill the van with parcels.
    """

    waiting: list[str] = field(default_factory=list)
    """
    The parcels not loaded yet.
    """

    def run(self, driver: str, /) -> None:
        """
        :param driver: Who drives the van
        :return: Nothing; the van is closed
        """
        while self.parcels_are_waiting():
            self.load_a_parcel()
        self.close_the_van(driver)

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
    def close_the_van(self, driver: str) -> None:
        """
        The van is closed.
        """


# %% branches without a condition


@dataclass
class LabelParcel(Flow[int, str]):
    """
    Label a parcel.
    """

    def run(self, weight: int, /) -> str:
        """
        :param weight: The parcel's weight, in grams
        :return: The parcel's label
        """
        if HEAVY_GRAMS < weight:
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
class ShipParcel(Flow[str, str]):
    """
    Ship a parcel.
    """

    def run(self, parcel: str, /) -> str:
        """
        :param parcel: A parcel
        :return: The courier's receipt
        """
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
class ReturnParcel(Flow[str, str]):
    """
    Take a parcel back.
    """

    def run(self, parcel: str, /) -> str:
        """
        :param parcel: A returned parcel
        :return: What was done with it
        """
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
class SealByName(Flow[int, str]):
    """
    Seal a box by the name of its step.
    """

    def run(self, count: int, /) -> str:
        """
        :param count: The number of parcels in the box
        :return: The sealed box's label
        """
        step_name = "seal_the_box"
        return getattr(self, step_name)(count)

    @step
    def seal_the_box(self, count: int) -> str:
        """
        The box is sealed and labelled.
        """
        return f"{count} parcels"


# %% a negated condition


@dataclass
class CheckParcel(Flow[str, str]):
    """
    Check a parcel before it leaves.
    """

    def run(self, parcel: str, /) -> str:
        """
        :param parcel: A parcel
        :return: The parcel, dispatched
        """
        if not self.parcel_is_sealed(parcel):
            parcel = self.seal(parcel)
        return self.dispatch(parcel)

    @condition
    def parcel_is_sealed(self, parcel: str) -> bool:
        """
        Whether the parcel is sealed.
        """
        return parcel.endswith("sealed")

    @step
    def seal(self, parcel: str) -> str:
        """
        The parcel is sealed.
        """
        return f"{parcel} sealed"

    @step
    def dispatch(self, parcel: str) -> str:
        """
        The parcel leaves the shop.
        """
        return f"dispatched {parcel}"


# %% a choice between several branches


@dataclass
class SortParcel(Flow[int, str]):
    """
    Send a parcel the way its weight allows.
    """

    def run(self, weight: int, /) -> str:
        """
        :param weight: The parcel's weight, in grams
        :return: How the parcel is sent
        """
        if weight > 1000:
            return self.send_by_freight(weight)
        elif weight > 100:
            return self.send_by_post(weight)
        return self.send_as_letter(weight)

    @step
    def send_by_freight(self, weight: int) -> str:
        """
        A heavy parcel goes by freight.
        """
        return f"freight {weight}"

    @step
    def send_by_post(self, weight: int) -> str:
        """
        A parcel goes by post.
        """
        return f"post {weight}"

    @step
    def send_as_letter(self, weight: int) -> str:
        """
        A light parcel goes as a letter.
        """
        return f"letter {weight}"


# %% a run calling more than its steps


@dataclass
class PostParcel(Flow[str, str]):
    """
    Post a parcel under its label.
    """

    def run(self, parcel: str, /) -> str:
        """
        :param parcel: A parcel
        :return: The posted parcel's label
        """
        label = parcel.upper()
        return self.post(label)

    @step
    def post(self, label: str) -> str:
        """
        The parcel is posted.
        """
        return f"posted {label}"
