"""
What a ``pyproject.toml`` of the workspace lists for the tests it runs.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Annotated

from basstler.json_model import ValidatedJSONModel
from basstler.locations import WorkspaceLocation
from basstler.text_file import TextFile
from pydantic import Field

# %% the dependency groups


class DependencyGroups(ValidatedJSONModel):
    """
    A ``pyproject.toml``'s ``[dependency-groups]`` table.
    """

    development: Annotated[tuple[str, ...], Field(alias="dev")] = ()
    """
    The requirement specifiers its tests need besides the distribution itself.
    """


class DevelopmentRequirements(ValidatedJSONModel):
    """
    The part of a ``pyproject.toml`` that says what its tests need.
    """

    dependency_groups: Annotated[DependencyGroups, Field(alias="dependency-groups")] = (
        DependencyGroups()
    )
    """
    Its dependency groups.
    """

    @classmethod
    def read(cls, directory: Path) -> DevelopmentRequirements:
        """
        :param directory: A distribution's directory in the workspace, or the
            workspace's root.
        :return: What its ``pyproject.toml`` lists for its tests.
        """
        return cls.from_json(
            tomllib.loads(TextFile(directory / WorkspaceLocation.METADATA).read())
        )
