"""
Tests for :mod:`basstler.code_rules.downstream_requirements`: reporting a distribution's
requirement of a distribution that requires basstler.
"""

from __future__ import annotations

from basstler.code_rules.checker import CodeRulesCheck
from basstler.code_rules.downstream_requirements import DownstreamRequirementChecker
from basstler.locations import PackageLocation, WorkspaceLocation
from basstler.package_map import Workspace

from basstler_testing.constants.paths import DownstreamRequirementSnippet

from .marked_snippet import MarkedSnippet

# %% the dataset's workspace


def dataset_checker() -> DownstreamRequirementChecker:
    """
    :return: A checker of the dataset's workspace.
    """
    return DownstreamRequirementChecker(
        Workspace(DownstreamRequirementSnippet.DIRECTORY.value)
    )


def test_a_requirement_through_the_sibling_pins_hook_is_reported():
    """
    ``krrood-development-tools`` among the sibling-pins hook's requirements is reported;
    ``krrood-core`` beside it is not.
    """
    snippet = MarkedSnippet(DownstreamRequirementSnippet.SIBLING_PINS)
    assert snippet.reported_lines(dataset_checker()) == snippet.marked_lines


def test_a_requirement_in_the_project_table_is_reported_however_it_is_spelled():
    """
    A requirement in ``[project]`` is reported whatever case and separators spell the
    distribution's name.
    """
    snippet = MarkedSnippet(DownstreamRequirementSnippet.PROJECT_DEPENDENCIES)
    assert snippet.reported_lines(dataset_checker()) == snippet.marked_lines


def test_metadata_declaring_no_distribution_is_not_checked():
    """
    The workspace's own metadata declares no distribution, so its dependency group is
    not reported.
    """
    snippet = MarkedSnippet(DownstreamRequirementSnippet.WORKSPACE_METADATA)
    assert snippet.reported_lines(dataset_checker()) == []


# %% this repository


def test_no_distribution_of_the_repository_requires_a_downstream_distribution():
    """
    No basstler distribution requires a distribution that requires basstler.
    """
    workspace = Workspace(PackageLocation.SOURCE_TREE.value)
    violations = CodeRulesCheck((DownstreamRequirementChecker(workspace),)).violations(
        [
            directory / WorkspaceLocation.METADATA
            for directory in workspace.package_directories
        ]
    )
    assert [violation.render() for violation in violations] == []
