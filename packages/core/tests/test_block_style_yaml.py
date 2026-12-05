"""
Tests that data is written as YAML in block style, its keys in their order.
"""

from __future__ import annotations

from basstler.block_style_yaml import BlockStyleYaml
from basstler.text_file import TextFile
from basstler_testing.constants.paths import BlockStyleYamlSnippet

# %% writing


def test_data_is_written_in_block_style_its_keys_in_order_and_long_text_folded():
    """
    A mapping with a key out of alphabetical order, text outside ASCII and a text longer
    than a line is written as the kept document.
    """
    data = {
        "title": "Bestellung bestätigt ✓",
        "id": "order",
        "description": (
            "The basket is priced, nothing more happens when it is empty, and "
            "otherwise the payment is taken and the receipt sent."
        ),
        "tags": ["shop", "orders"],
    }

    text = BlockStyleYaml().render(data)

    assert text == TextFile(BlockStyleYamlSnippet.ORDER).read()
