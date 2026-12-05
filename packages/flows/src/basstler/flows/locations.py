"""
The files and directories the flows name.
"""

from __future__ import annotations

from pathlib import Path

from basstler.locations import PathEnumeration


class FlowsLocation(PathEnumeration):
    """
    The directories flow files are written to, relative to the project's root.
    """

    FLOW_FILES = Path(".reviewer") / "flows"
    """
    The flow files a review interface shows, one per flow.
    """
