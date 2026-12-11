"""
Tests for :mod:`basstler.package_layout`: the modules this package contains.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.package_layout import package_modules
from basstler.text_file import TextFile

# %% listing the modules


def test_listing_the_modules_reads_no_module_s_source(monkeypatch: pytest.MonkeyPatch):
    """
    A module's source is read only when it is asked whether it is an entry point, so a
    caller wanting the names alone pays for no parse of the package.
    """
    read_sources: list[Path] = []

    def record_read(text_file: TextFile) -> str:
        """
        Record the file read in place of reading it.

        :param text_file: The file read.
        :return: No text.
        """
        read_sources.append(text_file.path)
        return ""

    monkeypatch.setattr(TextFile, TextFile.read.__name__, record_read)

    package_modules.__wrapped__()

    assert read_sources == []
