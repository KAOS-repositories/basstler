"""
A flow whose run reaches past its steps to call one of its ports directly.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.flows.construct import Flow, step


@dataclass
class WeighParcel(Flow[str, str]):
    """
    Weigh a parcel and print its label.
    """

    scale: object
    """
    The scale the parcel is weighed on.
    """

    def run(self, parcel: str, /) -> str:
        weight = self.scale.weigh(parcel)
        return self.print_the_label(weight)

    @step
    def print_the_label(self, weight: int) -> str:
        """
        The label names the parcel's weight.
        """
        return f"{weight} g"
