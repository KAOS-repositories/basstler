"""
Data written as YAML the way basstler's files hold it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import yaml

# %% writing


@dataclass(frozen=True)
class BlockStyleYaml:
    """
    YAML in block style, mappings keeping the order of their keys, text outside ASCII
    written as it is.
    """

    line_width: int = 88
    """
    The width long texts are folded at, in characters.
    """

    def render(self, data: Any) -> str:
        """
        :param data: Mappings, sequences and scalars to write.
        :return: *data* as YAML text.
        """
        return yaml.safe_dump(
            data, sort_keys=False, allow_unicode=True, width=self.line_width
        )
