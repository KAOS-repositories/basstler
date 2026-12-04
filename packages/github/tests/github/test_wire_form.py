"""
Tests for the forms GitHub's payloads write a branch, a pull request or a repository in.
"""

from __future__ import annotations

from typing import Annotated

import pytest
from pydantic import ValidationError

from basstler.git.branch import Branch
from basstler.github.exceptions import RepositoryUnknown
from basstler.github.repository import (
    HasRepository,
    MalformedRepositoryError,
    Repository,
)
from basstler.github.repository_details import RepositoryDetails, RepositoryDetailsRead
from basstler.github.rest_models import PullRequestEnd, PullRequestEndForm
from basstler.github.wire_form import RepositoryFullName
from basstler.json_model import ValidatedJSONModel


REPOSITORY = Repository("an-owner", "a-project")
"""
The repository every payload in these tests is read from.
"""

FORK = Repository("a-forker", "a-project")
"""
A fork of :data:`REPOSITORY`.
"""

DETAILS = {"default_branch": "trunk", "fork": False, "private": False}
"""
A repository resource of a repository that is no fork.
"""

# %% a branch named by text


def test_a_branch_named_by_text_belongs_to_the_repository_read():
    details = RepositoryDetailsRead(REPOSITORY).parse(DETAILS)

    assert details.default_branch == Branch(REPOSITORY, DETAILS["default_branch"])


def test_a_branch_named_by_text_outside_a_read_has_no_repository():
    with pytest.raises(ValidationError) as raised:
        RepositoryDetails.from_json(DETAILS)

    assert isinstance(raised.value.errors()[0]["ctx"]["error"], RepositoryUnknown)


def test_a_branch_named_by_text_is_written_as_its_name():
    details = RepositoryDetailsRead(REPOSITORY).parse(DETAILS)

    assert details.to_json()["default_branch"] == details.default_branch.name


# %% a branch of a repository the payload names


def test_a_fork_s_parent_default_branch_belongs_to_the_parent():
    details = RepositoryDetailsRead(FORK).parse(
        {
            **DETAILS,
            "fork": True,
            "parent": {"full_name": REPOSITORY.full_name, "default_branch": "main"},
        }
    )

    assert details.parent.default_branch == Branch(REPOSITORY, "main")


def test_a_pull_request_end_belongs_to_the_repository_its_payload_names():
    end = PullRequestEndForm().read(
        {"ref": "topic", "sha": "a-commit", "repo": {"full_name": FORK.full_name}},
        HasRepository(REPOSITORY),
    )

    assert end == PullRequestEnd(FORK, "topic", "a-commit")


def test_a_pull_request_end_whose_repository_was_deleted_cannot_be_read():
    with pytest.raises(RepositoryUnknown):
        PullRequestEndForm().read(
            {"ref": "topic", "sha": "a-commit", "repo": None}, None
        )


def test_a_pull_request_end_is_written_back_as_it_was_read():
    end = PullRequestEnd(FORK, "topic", "a-commit")
    form = PullRequestEndForm()

    assert form.read(form.write(end), None) == end


# %% a repository named by its full name


class RepositoryNamingPayload(ValidatedJSONModel):
    """
    A payload naming one repository by its full name.
    """

    repository: Annotated[Repository, RepositoryFullName()]
    """
    The repository the payload names.
    """


def test_a_repository_named_by_its_full_name_is_read_as_that_repository():
    """
    ``owner/name`` reads as the repository of that owner and name.
    """
    payload = RepositoryNamingPayload.from_json({"repository": FORK.full_name})

    assert payload.repository == FORK


def test_a_repository_named_by_its_full_name_is_written_as_its_full_name():
    """
    Writing gives back the ``owner/name`` the payload was read from.
    """
    payload = RepositoryNamingPayload(FORK)

    assert payload.to_json() == {"repository": FORK.full_name}


def test_a_repository_named_without_its_owner_cannot_be_read():
    """
    A bare name is refused for the reason :meth:`Repository.parse` refuses it.
    """
    with pytest.raises(ValidationError) as raised:
        RepositoryNamingPayload.from_json({"repository": FORK.name})

    assert isinstance(
        raised.value.errors()[0]["ctx"]["error"], MalformedRepositoryError
    )
