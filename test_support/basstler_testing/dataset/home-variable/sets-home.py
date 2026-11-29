"""
Moves the home directory by setting ``HOME``, which Windows ignores.
"""

from __future__ import annotations


def test_with_a_home(tmp_path, monkeypatch):
    """
    Sets ``HOME`` in both quotings.
    """
    monkeypatch.setenv("HOME", str(tmp_path))  # violation
    monkeypatch.setenv("HOME", str(tmp_path))  # violation
