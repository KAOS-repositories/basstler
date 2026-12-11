"""
Tests for json_model.py: reading one model from each shape a payload arrives in.
"""

from __future__ import annotations

from pydantic import ConfigDict

from basstler.json_model import RenamedKeys, ValidatedJSONModel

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
