"""
Sets variables other than ``HOME``, or names one only at runtime.
"""

from __future__ import annotations


def test_with_other_variables(tmp_path, monkeypatch, name):
    """
    Sets the cache directory, a variable whose name holds ``HOME``, and one by name.
    """
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    monkeypatch.setenv("HOMEBREW_PREFIX", str(tmp_path))
    monkeypatch.setenv(name, str(tmp_path))
