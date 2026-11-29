"""
Tests for repositories given on the command line.
"""

from __future__ import annotations

from cyclopts import App

from basstler.github.repository import Repository
from basstler.github.repository_option import RepositoryArguments

# %% a repeated option


def test_a_repeated_option_collects_each_repository_in_order():
    """
    Each ``--repository`` given adds its repository, in the order given.
    """
    app = App()

    @app.default
    def command(*, repository: RepositoryArguments = ()) -> tuple[Repository, ...]:
        """
        Answer the repositories the option was given.
        """
        return repository

    _, bound, _ = app.parse_args(["--repository", "owner/a", "--repository", "owner/b"])

    assert bound.kwargs["repository"] == (
        Repository("owner", "a"),
        Repository("owner", "b"),
    )


def test_an_option_given_no_repository_keeps_its_default():
    """
    An option never given is left to the parameter's default.
    """
    app = App()

    @app.default
    def command(*, repository: RepositoryArguments = ()) -> tuple[Repository, ...]:
        """
        Answer the repositories the option was given.
        """
        return repository

    _, bound, _ = app.parse_args([])

    assert "repository" not in bound.kwargs
