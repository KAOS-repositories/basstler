"""
Which distributions' tests a change can affect, so a pull request runs only those on
Windows.

Usage:
    git diff --name-only <base>...<head> | "${BASSTLER_PYTHON}" -m basstler.affected_tests
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path, PurePosixPath

import rustworkx
from cyclopts import App

from basstler.locations import WorkspaceLocation
from basstler.package_map import Distribution, Workspace
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which prints the command's answer.
"""

# %% the selection


class ProseSuffix(StrEnum):
    """
    The suffixes of files no test runs differently on Windows.
    """

    MARKDOWN = ".md"


@dataclass(frozen=True)
class AffectedDistributions:
    """
    The distributions whose tests a set of changed files can make pass or fail.
    """

    workspace: Workspace
    """
    The workspace the files belong to.
    """

    @cached_property
    def directories(self) -> dict[Distribution, Path]:
        """
        Each distribution's directory, relative to the workspace's root.
        """
        return {
            declaration.distribution: directory.relative_to(self.workspace.root)
            for declaration, directory in zip(
                self.workspace.package_map.declarations,
                self.workspace.package_directories,
                strict=True,
            )
        }

    def of_changed_files(self, paths: Iterable[PurePosixPath]) -> list[Path]:
        """
        :param paths: The changed files, relative to the workspace's root.
        :return: The directory of each distribution whose tests they can affect, in
            name order.
        """
        affected = {
            distribution
            for path in paths
            for distribution in self.of_changed_file(path)
        }
        return [
            directory
            for distribution, directory in self.directories.items()
            if distribution in affected
        ]

    def of_changed_file(self, path: PurePosixPath) -> set[Distribution]:
        """
        :param path: A changed file, relative to the workspace's root.
        :return: A distribution's own when it changes only its tests, that distribution
            and every one depending on it when it changes its code, none for prose
            outside the distributions and the shared test helpers, and every
            distribution for anything else, which the tests of most of them read.
        """
        owner = next(
            (
                distribution
                for distribution, directory in self.directories.items()
                if path.is_relative_to(directory.as_posix())
            ),
            None,
        )
        if owner is None:
            shared = path.is_relative_to(WorkspaceLocation.TEST_SUPPORT.as_posix())
            if path.suffix == ProseSuffix.MARKDOWN and not shared:
                return set()
            return set(self.directories)
        tests = PurePosixPath(self.directories[owner].as_posix()) / (
            WorkspaceLocation.TESTS.as_posix()
        )
        if path.is_relative_to(tests):
            return {owner}
        return {owner, *self.dependents_of(owner)}

    def dependents_of(self, distribution: Distribution) -> set[Distribution]:
        """
        :return: Every distribution depending on *distribution*, directly or through
            another.
        """
        graph = self.workspace.package_map.dependency_graph
        node = next(
            index for index in graph.node_indices() if graph[index] is distribution
        )
        return {graph[index] for index in rustworkx.ancestors(graph, node)}


# %% the command

app = App(help=__doc__)
"""
The command.
"""


@app.default
def print_affected_directories(*, root: Path = Path()) -> None:
    """
    Print the directory of each distribution whose tests the files named on standard
    input can affect, each with a trailing slash, on one line.

    :param root: The workspace's root, which the names are relative to.
    """
    paths = [PurePosixPath(line.strip()) for line in sys.stdin if line.strip()]
    directories = AffectedDistributions(Workspace(root.resolve())).of_changed_files(
        paths
    )
    logger.info(" ".join(f"{directory.as_posix()}/" for directory in directories))


if __name__ == "__main__":
    app()
