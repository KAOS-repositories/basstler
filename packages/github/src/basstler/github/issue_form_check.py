"""
Refuse an issue opened through GitHub's command line whose body does not follow one of
the repository's issue forms: the hook Claude Code runs before ``Bash``, which says
nothing for any other command.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.github.issue_form_check < <hook input>
"""

from __future__ import annotations

import json
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass

from cyclopts import App

from basstler.class_property import classproperty
from basstler.exit_codes import StackExitCode
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubAttemptReader, GitHubRestClient
from basstler.github.issue_creation_command import (
    IssueCreationCommand,
    IssueCreationOption,
)
from basstler.github.issue_form import (
    FormAnswerPlaceholder,
    FormField,
    IssueForm,
    IssueForms,
)
from basstler.github.locations import GitHubTemplate
from basstler.github.remote import GitHubRemote
from basstler.playbook.pre_tool_use import (
    PermissionDecision,
    ShellCall,
    ToolCallAnswer,
    ToolCallDecision,
)
from basstler.render_common import TemplatePage
from basstler.session_tool import BuiltInTool

# %% why an issue is refused


@dataclass(frozen=True)
class IssueFormRefusal(TemplatePage, ABC):
    """
    Why an issue is not opened as written, with the forms its body has to follow.
    """

    issue_forms: IssueForms
    """
    The forms of the repository the issue is opened in.
    """

    @property
    @abstractmethod
    def problem(self) -> str:
        """
        What is wrong with the command, in a sentence.
        """

    @classproperty
    def template(cls) -> str:
        return GitHubTemplate.ISSUE_FORM_REFUSAL.name

    @property
    def denial(self) -> ToolCallAnswer:
        """
        The hook's answer denying the command, telling the session how to write it.
        """
        reason = self.render_template(
            problem=self.problem,
            repository=self.issue_forms.repository.full_name,
            forms=self.issue_forms.forms,
            no_response=FormAnswerPlaceholder.NO_RESPONSE,
            body_option=IssueCreationOption.BODY.long_spelling,
            body_file_option=IssueCreationOption.BODY_FILE.long_spelling,
            issue_type_option=IssueCreationOption.ISSUE_TYPE.long_spelling,
        )
        return ToolCallAnswer(ToolCallDecision(PermissionDecision.DENY, reason.strip()))


@dataclass(frozen=True)
class BodyNotGiven(IssueFormRefusal):
    """
    The command line neither holds the body nor names a file holding it.
    """

    @property
    def problem(self) -> str:
        return (
            "The issue's body is not on the command line: pass it with "
            f"`{IssueCreationOption.BODY.long_spelling}` or "
            f"`{IssueCreationOption.BODY_FILE.long_spelling} <file>`."
        )


@dataclass(frozen=True)
class BodyFollowsNoForm(IssueFormRefusal):
    """
    The body does not hold the headings of any form, in its order.
    """

    @property
    def problem(self) -> str:
        return (
            "The issue's body does not follow any of "
            f"{self.issue_forms.repository.full_name}'s issue forms."
        )


@dataclass(frozen=True)
class RequiredFieldsUnanswered(IssueFormRefusal):
    """
    The body follows a form but leaves fields it requires without an answer.
    """

    form: IssueForm
    """
    The form the body follows.
    """

    unanswered: tuple[FormField, ...]
    """
    The required fields left without an answer, in the form's order.
    """

    @property
    def problem(self) -> str:
        labels = ", ".join(
            form_field.attributes.label for form_field in self.unanswered
        )
        return (
            f"The issue's body follows the form {self.form.name!r} but leaves "
            f"fields it requires without an answer: {labels}."
        )


@dataclass(frozen=True)
class IssueTypeMismatch(IssueFormRefusal):
    """
    The body follows a form that sets an issue type the command does not give.
    """

    form: IssueForm
    """
    The form the body follows.
    """

    given_type: str | None
    """
    The type the command gives, ``None`` when it gives none.
    """

    @property
    def problem(self) -> str:
        given = "none" if self.given_type is None else repr(self.given_type)
        return (
            f"The form {self.form.name!r} opens issues of type {self.form.issue_type!r},"
            f" but the command gives {given}: pass "
            f"`{IssueCreationOption.ISSUE_TYPE.long_spelling} {self.form.issue_type}`."
        )


# %% the check


@dataclass(frozen=True)
class IssueFormCheck:
    """
    Decides whether a shell command opening an issue follows the repository's forms.
    """

    client: GitHubAttemptReader
    """
    Reads the forms of the repository the issue is opened in.
    """

    remote: str = "origin"
    """
    The remote whose repository the issue is opened in when the command names none.
    """

    def answer(self, call: ShellCall) -> ToolCallAnswer | None:
        """
        :param call: The tool call about to run.
        :return: The answer denying it when it opens an issue whose body or type does
            not follow the repository's forms, ``None`` to leave it to the normal
            permission flow.
        """
        if call.tool_name != BuiltInTool.RUN_SHELL_COMMAND:
            return None
        command = IssueCreationCommand.from_command_line(call.tool_input.command)
        if command is None or command.opens_browser:
            return None
        repository = (
            command.repository
            or GitHubRemote(
                GitCommandRunner(call.working_directory), self.remote
            ).github_repository
        )
        if repository is None:
            return None
        issue_forms = IssueForms.read(repository, self.client)
        if not issue_forms.forms:
            return None
        refusal = self.refusal(
            issue_forms, command.body(call.working_directory), command.issue_type
        )
        return None if refusal is None else refusal.denial

    @staticmethod
    def refusal(
        issue_forms: IssueForms, issue_body: str | None, issue_type: str | None
    ) -> IssueFormRefusal | None:
        """
        :param issue_forms: The forms of the repository the issue is opened in.
        :param issue_body: The issue's body, ``None`` when the command does not give it.
        :param issue_type: The issue's type, ``None`` when the command does not give it.
        :return: Why the issue is refused, ``None`` when it follows one of the forms.
        """
        if issue_body is None:
            return BodyNotGiven(issue_forms)
        filled = issue_forms.form_followed_by(issue_body)
        if filled is None:
            return BodyFollowsNoForm(issue_forms)
        unanswered = filled.unanswered_required_fields
        if unanswered:
            return RequiredFieldsUnanswered(issue_forms, filled.form, unanswered)
        if filled.form.issue_type not in (None, issue_type):
            return IssueTypeMismatch(issue_forms, filled.form, issue_type)
        return None


# %% the command line

app = App(help=__doc__)
"""
The command, which reads the hook input from standard input.
"""


@app.default
def answer_hook() -> StackExitCode:
    """
    Print the answer denying the command on standard output, and nothing when it opens
    no issue or its issue follows the repository's forms.

    :return: :attr:`StackExitCode.SUCCESS`, also when nothing is printed.
    """
    call = ShellCall.from_json(json.loads(sys.stdin.read()))
    answer = IssueFormCheck(GitHubRestClient()).answer(call)
    if answer is not None:
        sys.stdout.write(json.dumps(answer.to_json()))
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    app()
