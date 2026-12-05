"""
The shared fixtures the flows tests use.
"""

from __future__ import annotations

from basstler_testing.flow_examples import (
    complete_kiosk,
    incomplete_kiosk,
    toy_shop_importable,
)

# %% the fixtures pytest finds here

__all__ = ["complete_kiosk", "incomplete_kiosk", "toy_shop_importable"]
