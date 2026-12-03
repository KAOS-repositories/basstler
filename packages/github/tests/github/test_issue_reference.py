"""
Tests for basstler.github.issue_reference: an issue or pull request written as ``#12``,
``12`` or its page's URL.
"""

from __future__ import annotations

import pytest

from basstler.github.issue_reference import IssueReference
from basstler.github.repository import PullRequestReference, Repository

# %% reading what the user wrote

CHECKOUT_REPOSITORY = Repository("owner", "repo")
"""
The repository a reference without a URL belongs to.
"""


@pytest.mark.parametrize(
    ("text", "reference"),
    [
        ("#12", IssueReference(CHECKOUT_REPOSITORY, 12)),
        ("12", IssueReference(CHECKOUT_REPOSITORY, 12)),
        (
            "https://github.com/someone/else/pull/3",
            IssueReference(Repository("someone", "else"), 3),
        ),
        (
            "https://github.com/someone/else/issues/4",
            IssueReference(Repository("someone", "else"), 4),
        ),
        ("#", None),
        ("12a", None),
        ("fix the login page", None),
        ("https://github.com/someone/else/tree/4", None),
    ],
)
def test_a_written_reference_names_its_number_and_repository(
    text: str, reference: IssueReference | None
):
    assert IssueReference.from_text(text, CHECKOUT_REPOSITORY) == reference


def test_the_number_names_the_pull_request_of_that_number():
    reference = IssueReference(CHECKOUT_REPOSITORY, 12)

    assert reference.pull_request == PullRequestReference(CHECKOUT_REPOSITORY, 12)
