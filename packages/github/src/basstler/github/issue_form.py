"""
A repository's issue forms, read from its default branch, and the body GitHub lays out
from a form's answers.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Annotated, Literal

import yaml
from pydantic import Field

from basstler.github.client import GitHubAttemptReader
from basstler.github.file_proposal import FileRead
from basstler.github.locations import GitHubProjectLocation
from basstler.github.post import PostSection
from basstler.github.repository import Repository
from basstler.json_model import ValidatedJSONModel

# %% the elements of a form


class FormAnswerPlaceholder(StrEnum):
    """
    What GitHub writes in place of an answer.
    """

    NO_RESPONSE = "_No response_"
    """
    The answer to a field left empty.
    """


class MarkdownElement(ValidatedJSONModel):
    """
    Text a form shows to whoever fills it in, which the issue's body leaves out.
    """

    kind: Annotated[Literal["markdown"], Field(alias="type")]
    """
    The element's type, as the form names it.
    """


class FieldAttributes(ValidatedJSONModel):
    """
    How a field of a form is shown.
    """

    label: str
    """
    The field's title, which heads its answer in the issue's body.
    """


class FieldValidations(ValidatedJSONModel):
    """
    What GitHub checks of a field's answer before it opens the issue.
    """

    required: bool = False
    """
    Whether the field has to be answered.
    """


class FormField(ValidatedJSONModel):
    """
    A field of a form, whose answer the issue's body holds under its label.
    """

    kind: Annotated[
        Literal["textarea", "input", "dropdown", "checkboxes"], Field(alias="type")
    ]
    """
    The element's type, as the form names it.
    """

    attributes: FieldAttributes
    """
    How the field is shown.
    """

    validations: FieldValidations = Field(default_factory=FieldValidations)
    """
    What GitHub checks of the answer.
    """

    @property
    def section(self) -> PostSection:
        """
        The part of the issue's body holding the field's answer.
        """
        return PostSection(self.attributes.label)


# %% a form


@dataclass(frozen=True)
class FieldAnswer:
    """
    The answer an issue's body gives one field of a form.
    """

    form_field: FormField
    """
    The field answered.
    """

    text: str
    """
    The text under the field's heading, stripped.
    """

    @property
    def is_missing(self) -> bool:
        """
        Whether the field is left without an answer.
        """
        return self.text in ("", FormAnswerPlaceholder.NO_RESPONSE)


class IssueForm(ValidatedJSONModel):
    """
    One of a repository's issue forms.
    """

    name: str
    """
    The form's name, as GitHub offers it.
    """

    description: str
    """
    What the form is for.
    """

    body: tuple[
        Annotated[MarkdownElement | FormField, Field(discriminator="kind")], ...
    ]
    """
    The form's elements, in order.
    """

    issue_type: Annotated[str | None, Field(alias="type")] = None
    """
    The type of the issues the form opens, ``None`` when it sets none.
    """

    @property
    def form_fields(self) -> tuple[FormField, ...]:
        """
        The elements whose answers the issue's body holds, in order.
        """
        return tuple(element for element in self.body if isinstance(element, FormField))

    def filled_by(self, issue_body: str) -> FilledForm | None:
        """
        :param issue_body: The body of an issue about to be opened.
        :return: The form with the answers the body gives, ``None`` when the body does
            not hold every field's heading on a line of its own, in the form's order.
        """
        lines = issue_body.splitlines()
        headings = [form_field.section.heading for form_field in self.form_fields]
        if not all(heading in lines for heading in headings):
            return None
        positions = [lines.index(heading) for heading in headings]
        if positions != sorted(positions):
            return None
        return FilledForm(
            self,
            tuple(
                FieldAnswer(
                    form_field, form_field.section.text_under_heading(lines, headings)
                )
                for form_field in self.form_fields
            ),
        )


@dataclass(frozen=True)
class FilledForm:
    """
    A form, with the answers an issue's body gives its fields.
    """

    form: IssueForm
    """
    The form the body follows.
    """

    answers: tuple[FieldAnswer, ...]
    """
    The answer to each of the form's fields, in order.
    """

    @property
    def unanswered_required_fields(self) -> tuple[FormField, ...]:
        """
        The fields the form requires that are left without an answer, in order.
        """
        return tuple(
            answer.form_field
            for answer in self.answers
            if answer.form_field.validations.required and answer.is_missing
        )


# %% reading a repository's forms


class FormFileSuffix(StrEnum):
    """
    The suffixes of a form's file; any other file in the directory is no form.
    """

    YML = ".yml"
    """
    The suffix GitHub's own examples use.
    """

    YAML = ".yaml"
    """
    The long spelling of the same.
    """


class DirectoryEntry(ValidatedJSONModel):
    """
    One entry of a directory, as the contents API lists it.
    """

    path: str
    """
    The entry's path from the repository's root.
    """

    @property
    def is_form(self) -> bool:
        """
        Whether the entry is an issue form's file.
        """
        entry = PurePosixPath(self.path)
        return (
            entry.suffix in tuple(FormFileSuffix)
            and entry.name != GitHubProjectLocation.ISSUE_TEMPLATE_CHOOSER.name
        )


@dataclass(frozen=True)
class IssueForms:
    """
    The issue forms on a repository's default branch.
    """

    repository: Repository
    """
    The repository whose forms these are.
    """

    forms: tuple[IssueForm, ...]
    """
    The forms, in the order their files are listed.
    """

    def form_followed_by(self, issue_body: str) -> FilledForm | None:
        """
        :param issue_body: The body of an issue about to be opened.
        :return: The form the body follows, with its answers, the one with the most
            fields where it follows several; ``None`` when it follows none.
        """
        filled_forms = [
            filled
            for form in self.forms
            if (filled := form.filled_by(issue_body)) is not None
        ]
        if not filled_forms:
            return None
        return max(filled_forms, key=lambda filled: len(filled.answers))

    @classmethod
    def read(cls, repository: Repository, client: GitHubAttemptReader) -> IssueForms:
        """
        :param repository: The repository to read the forms of.
        :param client: Reads the repository.
        :return: Its forms, none when it has no directory of them.
        :raises basstler.github.exceptions.GitHubCallFailed: If GitHub refuses a read
            for another reason.
        """
        listing = client.attempt_get(
            repository.contents_path(GitHubProjectLocation.ISSUE_FORMS.as_posix())
        )
        if listing.is_not_found:
            return cls(repository, ())
        entries = [
            DirectoryEntry.from_json(entry) for entry in listing.raise_if_failed()
        ]
        return cls(
            repository,
            tuple(
                cls.read_form(FileRead(repository, entry.path), client)
                for entry in entries
                if entry.is_form
            ),
        )

    @staticmethod
    def read_form(read: FileRead, client: GitHubAttemptReader) -> IssueForm:
        """
        :param read: The read of a form's file.
        :param client: Reads the repository.
        :return: The form the file declares.
        :raises basstler.github.exceptions.GitHubCallFailed: If GitHub refuses the read.
        """
        response = client.attempt_get(read.path)
        form_file = read.parse(response.raise_if_failed())
        return IssueForm.from_json(yaml.safe_load(form_file.text))
