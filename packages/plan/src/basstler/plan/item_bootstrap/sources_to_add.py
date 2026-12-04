"""
The sources a request adds to an item.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from krrood.patterns.mixin import Mixin

from basstler.plan.model import ReferenceSource

# %% sources a request adds


@dataclass(frozen=True, kw_only=True)
class HasSourcesToAdd(Mixin):
    """
    A request that adds sources to an item.
    """

    sources_to_add: list[ReferenceSource] = field(default_factory=list)
    """
    Pages to add to the item's sources, each replacing the source at its address.
    """
