"""
Tests for :mod:`basstler.class_name`.
"""

from __future__ import annotations

import pytest

from basstler.class_name import ClassNameWords, HyphenatedClassName

# %% hyphenating a class name


class PlanItemKickoffExample(HyphenatedClassName):
    """
    A class whose name has several words and a suffix.
    """


def test_the_words_of_a_class_name_are_hyphenated_in_lower_case():
    """
    Each capital starts a new word.
    """
    assert PlanItemKickoffExample.hyphenated_class_name() == "plan-item-kickoff-example"


class SendPDFReceiptExample(HyphenatedClassName):
    """
    A class whose name holds an acronym.
    """


def test_an_acronym_in_a_class_name_is_hyphenated_as_one_word():
    """
    An acronym stays one word, as :meth:`ClassNameWords.hyphenated` spells it.
    """
    assert SendPDFReceiptExample.hyphenated_class_name() == ClassNameWords.hyphenated(
        SendPDFReceiptExample.__name__
    )


def test_a_suffix_is_left_out_of_the_hyphenated_name():
    """
    The suffix named is dropped before the words are split.
    """
    assert (
        PlanItemKickoffExample.hyphenated_class_name("Example") == "plan-item-kickoff"
    )


# %% the words of a class name


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("PlanItemKickoff", ["Plan", "Item", "Kickoff"]),
        ("CIPipeline", ["CI", "Pipeline"]),
        ("HTTPSettings", ["HTTP", "Settings"]),
        ("PRReview", ["PR", "Review"]),
        ("Python3Wheel", ["Python3", "Wheel"]),
        ("HTTP2Upload", ["HTTP2", "Upload"]),
        ("Order_V2", ["Order", "V2"]),
        ("ÄnderungSenden", ["Änderung", "Senden"]),
        ("placeOrder", ["place", "Order"]),
        ("Plan", ["Plan"]),
        ("lowercase", ["lowercase"]),
        ("", []),
    ],
)
def test_the_words_of_a_class_name_start_at_each_capital_and_keep_an_acronym_whole(
    name: str, words: list[str]
):
    """
    Each name is listed beside the words it is spelled in; every character but an
    underscore between words is kept.
    """
    assert ClassNameWords.split(name) == words


@pytest.mark.parametrize(
    ("name", "hyphenated"),
    [
        ("PlaceOrder", "place-order"),
        ("SendPDFReceipt", "send-pdf-receipt"),
        ("HTTP2Upload", "http2-upload"),
    ],
)
def test_a_class_name_hyphenated_is_its_words_in_lower_case(name: str, hyphenated: str):
    """
    Each name is listed beside its hyphenated form, an acronym staying one word.
    """
    assert ClassNameWords.hyphenated(name) == hyphenated
