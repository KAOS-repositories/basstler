"""
A git commit, named by its object hash.
"""

from __future__ import annotations

from dataclasses import dataclass

# %% the commit


@dataclass(frozen=True)
class GitCommit:
    """
    One commit of a git repository.
    """

    object_hash: str
    """
    The commit's full object hash.
    """
