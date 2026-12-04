"""
The errors the shared test helpers raise.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from basstler.exceptions import DataclassException
from basstler.package_map import Distribution

# %% the suite's own environment


@dataclass
class IncompleteSuiteEnvironmentError(DataclassException, RuntimeError):
    """
    Raised when a stand-in for the package's environment would run an interpreter that
    lacks the full package, so a session start would install it into the suite's own
    environment while the suite runs.
    """

    interpreter: Path
    """
    The interpreter running the suite.
    """

    def error_message(self) -> str:
        return (
            f"{self.interpreter} has no {Distribution.META_PACKAGE} distribution "
            "installed, so a session start run against it would install it into the "
            "environment running this suite"
        )

    def suggest_correction(self) -> str:
        return (
            f"run the test in the tests of the {Distribution.META_PACKAGE} distribution, "
            "whose environment holds every distribution"
        )
