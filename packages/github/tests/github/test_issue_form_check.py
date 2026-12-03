"""
Tests for :mod:`basstler.github.issue_form_check` and :mod:`basstler.github.issue_form`:

refusing an issue whose body does not follow one of the repository's issue forms.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from basstler.git.commands import GitCommandRunner
from basstler.github.contribution import GitHubContribution
from basstler.github.git_objects import EncodedContent
from basstler.github.issue_form import IssueForm, IssueForms
from basstler.github.issue_form_check import (
    BodyFollowsNoForm,
    BodyNotGiven,
    IssueFormCheck,
    IssueTypeMismatch,
    RequiredFieldsUnanswered,
)
from basstler.github.locations import GitHubProjectLocation
from basstler.github.repository import Repository
from basstler.locations import BasstlerVariable, PluginLocation
from basstler.playbook.plugin import HookEvent, HookRegistrations
from basstler.playbook.pre_tool_use import (
    PermissionDecision,
    ShellArguments,
    ShellCall,
    ToolCallAnswer,
)
from basstler.session_tool import BuiltInTool
from basstler.text_file import TextFile

from basstler_testing.constants.paths import IssueFormSnippet
from basstler_testing.github.path_answering_client import PathAnsweringClient

# %% the repository and its forms

REPOSITORY = Repository("an-owner", "a-project")
"""
The repository the dataset's commands open their issues in.
"""


def forms_client() -> PathAnsweringClient:
    """
    :return: GitHub, serving the dataset's directory of forms as :data:`REPOSITORY`'s.
    """
    directory = GitHubProjectLocation.ISSUE_FORMS
    files = sorted(Path(IssueFormSnippet.FORMS).iterdir())
    answers = {
        REPOSITORY.contents_path(directory.as_posix()): [
            {"name": file.name, "path": (directory / file.name).as_posix()}
            for file in files
        ]
    }
    for file in files:
        answers[REPOSITORY.contents_path((directory / file.name).as_posix())] = {
            "sha": f"blob-of-{file.name}",
            "content": EncodedContent.encode(TextFile(file).read()),
        }
    return PathAnsweringClient(answers)


@pytest.fixture
def issue_forms() -> IssueForms:
    """
    :return: :data:`REPOSITORY`'s forms, as GitHub serves them.
    """
    return IssueForms.read(REPOSITORY, forms_client())


@pytest.fixture
def bug_report(issue_forms: IssueForms) -> IssueForm:
    """
    :return: The form that sets an issue type.
    """
    (form,) = [form for form in issue_forms.forms if form.issue_type is not None]
    return form


def shell(
    snippet: IssueFormSnippet,
    working_directory: Path = Path(IssueFormSnippet.COMMANDS),
    tool: str = BuiltInTool.RUN_SHELL_COMMAND,
) -> ShellCall:
    """
    :param snippet: A file holding the command line the call runs.
    :param working_directory: The directory the call runs in.
    :param tool: The tool called.
    :return: The hook input for that call.
    """
    return ShellCall(tool, ShellArguments(TextFile(snippet).read()), working_directory)


def answer_to(call: ShellCall) -> ToolCallAnswer | None:
    """
    :param call: A tool call about to run.
    :return: What the check answers, reading :data:`REPOSITORY`'s forms.
    """
    return IssueFormCheck(forms_client()).answer(call)


# %% reading the forms


def test_only_the_forms_in_the_directory_are_read(issue_forms: IssueForms):
    """
    The configuration of the page offering the forms and a Markdown template are no
    forms.
    """
    assert [form.name for form in issue_forms.forms] == [
        "Bug report",
        "Feature request",
    ]


def test_a_repository_without_forms_has_none():
    """
    A repository with no directory of forms has no forms.
    """
    assert IssueForms.read(REPOSITORY, PathAnsweringClient()).forms == ()


# %% leaving a command alone


@pytest.mark.parametrize(
    "snippet",
    [
        IssueFormSnippet.BUG_REPORT_IN_HERE_DOCUMENT,
        IssueFormSnippet.BODY_FILE,
        IssueFormSnippet.FEATURE_REQUEST_BY_ALIAS,
    ],
    ids=["here-document", "body file", "form setting no type"],
)
def test_an_issue_following_a_form_is_left_alone(snippet: IssueFormSnippet):
    """
    A body holding a form's headings in order, its required fields answered and its type
    given, is not refused.
    """
    assert answer_to(shell(snippet)) is None


@pytest.mark.parametrize(
    ("snippet", "tool"),
    [
        (IssueFormSnippet.ISSUE_LIST, BuiltInTool.RUN_SHELL_COMMAND),
        (IssueFormSnippet.FREE_FORM_BODY, BuiltInTool.ASK_USER),
        (IssueFormSnippet.IN_THE_BROWSER, BuiltInTool.RUN_SHELL_COMMAND),
    ],
    ids=["opens no issue", "another tool", "written in the browser"],
)
def test_a_command_that_writes_no_body_on_the_command_line_is_left_alone(
    snippet: IssueFormSnippet, tool: str
):
    """
    Only a shell command writing an issue's body on its command line is checked.
    """
    assert answer_to(shell(snippet, tool=tool)) is None


def test_a_repository_without_forms_takes_any_body():
    """
    A repository with no forms takes a body of any shape.
    """
    check = IssueFormCheck(PathAnsweringClient())

    assert check.answer(shell(IssueFormSnippet.FREE_FORM_BODY)) is None


# %% refusing a command


@pytest.mark.parametrize(
    "snippet",
    [IssueFormSnippet.FREE_FORM_BODY, IssueFormSnippet.HEADINGS_OUT_OF_ORDER],
    ids=["free-form", "headings out of order"],
)
def test_a_body_following_no_form_is_denied(
    snippet: IssueFormSnippet, issue_forms: IssueForms
):
    """
    A body without every heading of a form, in its order, is refused.
    """
    assert answer_to(shell(snippet)) == BodyFollowsNoForm(issue_forms).denial


def test_a_denial_lists_every_form_s_headings_in_order(issue_forms: IssueForms):
    """
    The reason shown to the session names each form's headings in the form's order.
    """
    answer = answer_to(shell(IssueFormSnippet.FREE_FORM_BODY))

    reason = answer.decision.reason
    for form in issue_forms.forms:
        positions = [
            reason.index(f"`{form_field.section.heading}`")
            for form_field in form.form_fields
        ]
        assert positions == sorted(positions)
    assert answer.decision.permission is PermissionDecision.DENY


@pytest.mark.parametrize(
    "snippet",
    [IssueFormSnippet.BODY_ON_STANDARD_INPUT, IssueFormSnippet.NO_BODY],
    ids=["standard input", "none"],
)
def test_a_body_not_on_the_command_line_is_denied(
    snippet: IssueFormSnippet, issue_forms: IssueForms
):
    """
    A body the hook cannot read is refused, asking for it on the command line.
    """
    assert answer_to(shell(snippet)) == BodyNotGiven(issue_forms).denial


def test_a_required_field_left_unanswered_is_denied(
    issue_forms: IssueForms, bug_report: IssueForm
):
    """
    A required field answered with GitHub's placeholder for no answer is refused.
    """
    platform = next(
        form_field
        for form_field in bug_report.form_fields
        if form_field.attributes.label == "Platform"
    )

    answer = answer_to(shell(IssueFormSnippet.BUG_REPORT_WITHOUT_PLATFORM))

    assert answer == (
        RequiredFieldsUnanswered(issue_forms, bug_report, (platform,)).denial
    )


@pytest.mark.parametrize(
    ("snippet", "given_type"),
    [
        (IssueFormSnippet.BUG_REPORT_WITHOUT_TYPE, None),
        (IssueFormSnippet.BUG_REPORT_OF_ANOTHER_TYPE, "Feature"),
    ],
    ids=["missing", "different"],
)
def test_an_issue_type_other_than_the_form_s_is_denied(
    snippet: IssueFormSnippet,
    given_type: str | None,
    issue_forms: IssueForms,
    bug_report: IssueForm,
):
    """
    A form setting an issue type needs the command to give that type.
    """
    answer = answer_to(shell(snippet))

    assert answer == IssueTypeMismatch(issue_forms, bug_report, given_type).denial


def test_a_denial_reads_back_as_written(issue_forms: IssueForms):
    """
    What the hook prints parses back into the same answer.
    """
    answer = BodyNotGiven(issue_forms).denial

    assert ToolCallAnswer.from_json(answer.to_json()) == answer


# %% the repository of the checkout


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """
    :return: A checkout whose origin is :data:`REPOSITORY`.
    """
    git = GitCommandRunner(tmp_path)
    git.run("init")
    git.run("remote", "add", "origin", f"https://github.com/{REPOSITORY.full_name}.git")
    return tmp_path


def test_a_command_naming_no_repository_is_checked_against_the_checkout_s(
    checkout: Path, issue_forms: IssueForms
):
    """
    Without ``--repo`` the issue is opened in the repository of the checkout's origin.
    """
    answer = answer_to(
        shell(IssueFormSnippet.FREE_FORM_BODY_FROM_THE_CHECKOUT, checkout)
    )

    assert answer == BodyFollowsNoForm(issue_forms).denial


def test_a_body_following_a_form_of_the_checkout_s_repository_is_left_alone(
    checkout: Path,
):
    """
    A here-document whose tabs bash strips follows the form its lines lay out.
    """
    call = shell(IssueFormSnippet.FEATURE_REQUEST_FROM_THE_CHECKOUT, checkout)

    assert answer_to(call) is None


def test_a_command_outside_a_checkout_naming_no_repository_is_left_alone(
    tmp_path: Path,
):
    """
    With no repository named or checked out, there are no forms to follow.
    """
    call = shell(IssueFormSnippet.FREE_FORM_BODY_FROM_THE_CHECKOUT, tmp_path)

    assert answer_to(call) is None


# %% registering the hook


def test_the_plugin_runs_the_check_before_each_spelling_of_issue_creation():
    """
    The plugin's hook registrations hold every hook this distribution contributes.
    """
    plugin_root = Path(os.environ[BasstlerVariable.PLUGIN_ROOT])
    registrations = HookRegistrations.from_json(
        json.loads(TextFile(plugin_root / PluginLocation.HOOK_REGISTRATIONS).read())
    )

    contributed = [
        hook.matcher_group for hook in GitHubContribution.playbook_components
    ]
    registered = registrations.hooks[HookEvent.PRE_TOOL_USE]
    assert [group for group in registered if group in contributed] == contributed
