"""
Tests for json_model.py: reading one model from each shape a payload arrives in, and
writing a dataclass out field by field.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath

from krrood.patterns.role import Role
from pydantic import ConfigDict

from basstler.json_model import (
    JSONSerializableDataclass,
    RenamedKeys,
    ValidatedJSONModel,
)

# %% a shape renaming some keys


class Greeting(ValidatedJSONModel):
    """
    A model whose fields every shape below shares.
    """

    sender_name: str
    """
    Who sent it.
    """

    text: str
    """
    What it says.
    """


class CamelCasedGreeting(
    Greeting, config=ConfigDict(alias_generator=RenamedKeys({"sender_name": "sender"}))
):
    """
    A shape that spells one key its own way and the other as the field is named.
    """


def test_a_shape_reads_its_renamed_keys_and_the_rest_by_field_name():
    """
    The renamed field is read under its key, the other under its own name.
    """
    greeting = CamelCasedGreeting.from_json({"sender": "Ada", "text": "hello"})

    assert (greeting.sender_name, greeting.text) == ("Ada", "hello")


def test_a_shape_writes_its_renamed_keys():
    """
    The shape writes the keys it reads.
    """
    greeting = CamelCasedGreeting.from_json({"sender": "Ada", "text": "hello"})

    assert greeting.to_json() == {"sender": "Ada", "text": "hello"}


def test_a_shape_lists_the_keys_it_reads():
    """
    The keys read are the renamed one and the field name kept.
    """
    assert CamelCasedGreeting.read_keys == frozenset({"sender", "text"})


# %% a dataclass written field by field


class Delivery(StrEnum):
    """
    How a parcel travels.
    """

    EXPRESS = "express"
    """
    Within a day.
    """


@dataclass(frozen=True)
class Destination:
    """
    A nested dataclass, written as its own fields.
    """

    city: str
    """
    The city it goes to.
    """


@dataclass(frozen=True)
class ParcelWithPrivateField(JSONSerializableDataclass):
    """
    A dataclass whose fields are written in their JSON form, its private field left out.
    """

    contents: PurePosixPath
    """
    A path, written as its text.
    """

    delivery: Delivery
    """
    An enum member, written as its value.
    """

    destinations: tuple[Destination, ...]
    """
    Nested dataclasses, written as a list.
    """

    _seal: str = "wax"
    """
    Private to Python, so never written.
    """


@dataclass(unsafe_hash=True)
class Parcel:
    """
    What a role is taken by.
    """

    weight_in_grams: int
    """
    How heavy it is.
    """


@dataclass(eq=False)
class ParcelInTransit(Role[Parcel], JSONSerializableDataclass):
    """
    A role written as its own fields and its taker's.
    """

    carrier_name: str = ""
    """
    Who carries it.
    """


def test_a_dataclass_is_written_as_its_public_fields_in_their_json_form():
    """
    Paths and enum members are written as text, nested dataclasses as objects and tuples
    as lists; the private field is left out.
    """
    parcel = ParcelWithPrivateField(
        PurePosixPath("books/novel.txt"), Delivery.EXPRESS, (Destination("Bremen"),)
    )

    assert parcel.to_json() == {
        "contents": str(parcel.contents),
        "delivery": Delivery.EXPRESS.value,
        "destinations": [{"city": "Bremen"}],
    }


def test_a_role_is_written_as_its_own_fields_and_its_takers():
    """
    The role's taker is written as the role's own fields, as the role presents them, and
    the role pattern's private fields are left out.
    """
    in_transit = ParcelInTransit(role_taker=Parcel(250), carrier_name="Ada")

    assert in_transit.to_json() == {"weight_in_grams": 250, "carrier_name": "Ada"}
