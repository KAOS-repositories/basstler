"""
The stand-in for the package's environment that session-start tests run against.
"""

from __future__ import annotations

import pytest

from basstler_testing import scratch_repository as scratch_repository_module
from basstler_testing.exceptions import IncompleteSuiteEnvironmentError
from basstler_testing.scratch_repository import ScratchRepository

# %% refusing an environment a session start would rewrite


def test_refuses_to_stand_in_with_an_interpreter_lacking_the_full_package(
    scratch_repository: ScratchRepository, monkeypatch
):
    monkeypatch.setattr(
        scratch_repository_module, "distributions", lambda **_: iter(())
    )

    with pytest.raises(IncompleteSuiteEnvironmentError):
        scratch_repository.install_package_environment()
