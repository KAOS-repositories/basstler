"""
The environment variables the flows read.
"""

from __future__ import annotations

from basstler.environment import EnvironmentVariable

# %% variables


class PytestWorkerVariable(EnvironmentVariable):
    """
    The variables a test process started by ``pytest-xdist`` is given.
    """

    WORKER = "PYTEST_XDIST_WORKER"
    """
    The worker's name, such as ``gw0``; unset in the process that starts the workers.
    """
