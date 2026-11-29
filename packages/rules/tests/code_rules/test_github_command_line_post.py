"""
Tests for :mod:`basstler.code_rules.github_command_line_post`: reporting command lines
that post on GitHub through its command line instead of a templated post.
"""

from __future__ import annotations

from basstler.code_rules.checker import CodeRulesCheck
from basstler.code_rules.github_command_line_post import GitHubCommandLinePostChecker
from basstler_testing.constants.paths import GitHubCommandLinePostSnippet

from .marked_snippet import MarkedSnippet

# %% command lines


def test_a_command_line_that_posts_is_reported():
    """
    A comment, an issue and a review are reported, whatever names the executable.
    """
    snippet = MarkedSnippet(GitHubCommandLinePostSnippet.POSTING_COMMANDS)
    assert snippet.reported_lines(GitHubCommandLinePostChecker()) == (
        snippet.marked_lines
    )


def test_a_command_line_that_only_reads_is_not_reported():
    """
    Reading issues and pull requests posts nothing, so it is not reported.
    """
    snippet = MarkedSnippet(GitHubCommandLinePostSnippet.READING_COMMANDS)
    assert snippet.reported_lines(GitHubCommandLinePostChecker()) == (
        snippet.marked_lines
    )


# %% this repository


def test_no_code_in_the_repository_posts_through_the_command_line(repository_sources):
    """
    Every issue and comment the package posts is a write built from a post.
    """
    violations = CodeRulesCheck((GitHubCommandLinePostChecker(),)).violations(
        repository_sources
    )
    assert [violation.render() for violation in violations] == []
