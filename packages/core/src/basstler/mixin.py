"""
A marker for classes that add behaviour to the classes inheriting them.

Copied from krrood :cite:`krrood` (``krrood.patterns.mixin``) until krrood's light core
is released.
"""

from __future__ import annotations

# %% mixins


class Mixin:
    """
    Marks a class as a mixin: a class that adds behaviour to its subclasses without
    deciding what they are.
    """
