"""
The shared fixtures the flows tests use.
"""

from __future__ import annotations

from basstler_testing.fixtures import (
    package_environment_of_the_suite,
    python3_directory,
)
from basstler_testing.flow_examples import (
    complete_kiosk,
    incomplete_kiosk,
    toy_shop_importable,
)

# %% the fixtures pytest finds here

__all__ = [
    "complete_kiosk",
    "incomplete_kiosk",
    "package_environment_of_the_suite",
    "python3_directory",
    "toy_shop_importable",
]
