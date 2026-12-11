"""
The web address GitHub shows a REST resource at, and links GitHub may report as null.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from basstler.json_model import RawValueReader, ValidatedJSONModel

# %% links


class AbsentAsEmpty(RawValueReader):
    """
    Reads a text GitHub reports as null as empty text.
    """

    def read(self, value: str | None) -> str:
        return value or ""


class HasWebUrl(ValidatedJSONModel):
    """
    A REST resource GitHub shows on github.com at a web address of its own.
    """

    web_url: Annotated[str, Field(alias="html_url")]
    """
    The address GitHub shows it at, a page or an anchor within one.
    """
