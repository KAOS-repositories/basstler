"""
Tests for :mod:`basstler.github.issue_creation_command`: reading the repository, body
and issue type a command line opening an issue gives.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.github.issue_creation_command import IssueCreationCommand
from basstler.github.repository import Repository
from basstler.text_file import TextFile

from basstler_testing.constants.paths import IssueFormSnippet

# %% reading a command line

REPOSITORY = Repository("an-owner", "a-project")
"""
The repository the dataset's commands open their issues in.
"""


def command_in(snippet: IssueFormSnippet) -> IssueCreationCommand:
    """
    :param snippet: A file holding a command line opening an issue.
    :return: The issue creation it runs.
    """
    command = IssueCreationCommand.from_command_line(TextFile(snippet).read())
    assert command is not None
    return command


def body_of(snippet: IssueFormSnippet) -> str | None:
    """
    :param snippet: A file holding a command line opening an issue.
    :return: The body it gives, run in the directory of the dataset's commands.
    """
    return command_in(snippet).body(Path(IssueFormSnippet.COMMANDS))


# %% the subcommand


def test_a_command_opening_no_issue_is_no_issue_creation():
    """
    Listing issues opens none.
    """
    command = TextFile(IssueFormSnippet.ISSUE_LIST).read()

    assert IssueCreationCommand.from_command_line(command) is None


# %% the repository


@pytest.mark.parametrize(
    "snippet",
    [
        IssueFormSnippet.BUG_REPORT_IN_HERE_DOCUMENT,
        IssueFormSnippet.BODY_FILE,
        IssueFormSnippet.FEATURE_REQUEST_BY_ALIAS,
    ],
    ids=["by name", "by its short option", "by URL"],
)
def test_the_repository_is_read_however_the_command_names_it(
    snippet: IssueFormSnippet,
):
    """
    ``--repo owner/name``, ``-R owner/name`` and ``--repo <URL>`` name one repository.
    """
    assert command_in(snippet).repository == REPOSITORY


def test_a_command_naming_no_repository_has_none():
    """
    Without ``--repo`` the command leaves the repository to the checkout.
    """
    assert command_in(
        IssueFormSnippet.FEATURE_REQUEST_FROM_THE_CHECKOUT
    ).repository is (None)


# %% the body


def test_a_here_document_body_is_read_as_its_text():
    """
    A body written as ``"$(cat <<'EOF' ...

    EOF)"`` is the text between its delimiters.
    """
    expected = TextFile(IssueFormSnippet.BUG_REPORT_BODY).read().removesuffix("\n")

    assert body_of(IssueFormSnippet.BUG_REPORT_IN_HERE_DOCUMENT) == expected


def test_a_body_file_is_read_relative_to_the_command_s_directory():
    """
    ``-F <file>`` reads the file the command's directory holds under that name.
    """
    expected = TextFile(IssueFormSnippet.BUG_REPORT_BODY).read()

    assert body_of(IssueFormSnippet.BODY_FILE) == expected


def test_a_here_document_stripping_tabs_is_read_without_them():
    """
    ``<<-`` strips each line's leading tabs, as bash does.
    """
    double_quoted = body_of(IssueFormSnippet.FEATURE_REQUEST_BY_ALIAS)

    assert body_of(IssueFormSnippet.FEATURE_REQUEST_FROM_THE_CHECKOUT) == (
        double_quoted.removesuffix("\n")
    )


@pytest.mark.parametrize(
    "snippet",
    [IssueFormSnippet.BODY_ON_STANDARD_INPUT, IssueFormSnippet.NO_BODY],
    ids=["standard input", "none before a chained command"],
)
def test_a_body_not_on_the_command_line_is_not_read(snippet: IssueFormSnippet):
    """
    A body read from standard input, or given only to a command chained after it, is not
    the issue's.
    """
    assert body_of(snippet) is None


# %% the issue type and the browser


@pytest.mark.parametrize(
    ("snippet", "issue_type"),
    [
        (IssueFormSnippet.BUG_REPORT_IN_HERE_DOCUMENT, "Bug"),
        (IssueFormSnippet.BUG_REPORT_OF_ANOTHER_TYPE, "Feature"),
        (IssueFormSnippet.BUG_REPORT_WITHOUT_TYPE, None),
    ],
    ids=["separate value", "attached value", "none"],
)
def test_the_issue_type_is_read_as_given(
    snippet: IssueFormSnippet, issue_type: str | None
):
    """
    ``--type Bug`` and ``--type=Feature`` each give their type.
    """
    assert command_in(snippet).issue_type == issue_type


@pytest.mark.parametrize(
    ("snippet", "opens_browser"),
    [
        (IssueFormSnippet.IN_THE_BROWSER, True),
        (IssueFormSnippet.BUG_REPORT_IN_HERE_DOCUMENT, False),
    ],
    ids=["--web", "on the command line"],
)
def test_an_issue_written_in_the_browser_is_told_apart(
    snippet: IssueFormSnippet, opens_browser: bool
):
    """
    ``--web`` leaves the body to the browser.
    """
    assert command_in(snippet).opens_browser is opens_browser
