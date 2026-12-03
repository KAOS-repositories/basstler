"""
An issue or pull request named the way a user writes it: ``#12``, ``12`` or its page's
URL.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from basstler.class_property import classproperty
from basstler.github.exceptions import MalformedIssueReferenceError
from basstler.github.repository import (
    GitHubAddress,
    HasRepository,
    NumberedPage,
    PullRequestReference,
    Repository,
)
from basstler.regular_expression import (
    CharacterClass,
    CharacterSet,
    RegularExpression,
)

# %% the reference


class IssueReferenceGroup(StrEnum):
    """
    The parts of a written reference its pattern captures.
    """

    OWNER = "owner"
    """
    The repository's owner, given only by a URL.
    """

    NAME = "name"
    """
    The repository's name, given only by a URL.
    """

    NUMBER = "number"
    """
    The issue's or pull request's number.
    """


@dataclass(frozen=True)
class IssueReference(HasRepository):
    """
    A number of a repository's issues and pull requests, which GitHub numbers together.
    """

    number: int
    """
    The issue's or pull request's number.
    """

    @classproperty
    def pattern(cls) -> re.Pattern[str]:
        """
        A whole written reference: ``#12``, ``12``, or an issue's or pull request's URL.
        """
        segment = CharacterSet.any_except("/").one_or_more()
        page_url = RegularExpression.sequence(
            f"{GitHubAddress.WEB}/",
            segment.captured_as(IssueReferenceGroup.OWNER),
            "/",
            segment.captured_as(IssueReferenceGroup.NAME),
            "/",
            RegularExpression.either(*NumberedPage),
            "/",
        )
        return RegularExpression.sequence(
            RegularExpression.either(
                page_url, RegularExpression.literal("#")
            ).optional(),
            CharacterClass.DIGIT.one_or_more().captured_as(IssueReferenceGroup.NUMBER),
        ).compiled()

    @classmethod
    def from_text(cls, text: str, repository: Repository) -> IssueReference | None:
        """
        :param text: What the user wrote.
        :param repository: The repository a reference without a URL belongs to.
        :return: The issue or pull request it names, ``None`` when it names none.
        """
        match = cls.pattern.fullmatch(text)
        if match is None:
            return None
        if match[IssueReferenceGroup.OWNER] is not None:
            return cls.from_page_url(text)
        return cls(repository, int(match[IssueReferenceGroup.NUMBER]))

    @classmethod
    def from_page_url(cls, url: str) -> IssueReference:
        """
        :param url: An issue's or pull request's page.
        :raises MalformedIssueReferenceError: If *url* is no such page.
        :return: The issue or pull request it shows.
        """
        match = cls.pattern.fullmatch(url)
        if match is None or match[IssueReferenceGroup.OWNER] is None:
            raise MalformedIssueReferenceError(url)
        return cls(
            Repository(
                match[IssueReferenceGroup.OWNER], match[IssueReferenceGroup.NAME]
            ),
            int(match[IssueReferenceGroup.NUMBER]),
        )

    @property
    def url(self) -> str:
        """
        The issue's page, which GitHub forwards to the pull request's when it is one.
        """
        return self.repository.issue_url(self.number)

    @property
    def pull_request(self) -> PullRequestReference:
        """
        The pull request of this number, should the number be one.
        """
        return PullRequestReference(self.repository, self.number)
