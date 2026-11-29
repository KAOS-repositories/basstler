"""
Tests for reading a paged GraphQL listing to its last page.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from basstler.github.graphql import GraphQLRequest
from basstler.github.graphql_listing import AttemptedGraphQLRequest, GraphQLListing
from basstler.github.review_models import PageInfo

# %% a listing of two connections


@dataclass(frozen=True)
class TwoConnectionPage:
    """
    One page of a query that pages two connections at once.
    """

    first: PageInfo
    """
    Where the first connection's page stands.
    """

    second: PageInfo
    """
    Where the second connection's page stands.
    """


def page_info(has_next_page: bool, end_cursor: str | None) -> dict[str, Any]:
    """
    :return: A ``pageInfo`` as GitHub answers it.
    """
    return {"hasNextPage": has_next_page, "endCursor": end_cursor}


@dataclass
class RecordedAnswers:
    """
    Answers each request with the next recorded result, keeping every request.
    """

    results: list[AttemptedGraphQLRequest]
    """
    The results, first first.
    """

    requests: list[GraphQLRequest] = field(default_factory=list)
    """
    Every request sent.
    """

    def attempt(self, request: GraphQLRequest) -> AttemptedGraphQLRequest:
        """
        :return: The next recorded result.
        """
        self.requests.append(request)
        return self.results.pop(0)


LISTING = GraphQLListing(
    "query",
    lambda result: TwoConnectionPage(
        PageInfo.from_json(result["first"]), PageInfo.from_json(result["second"])
    ),
    {
        "first_cursor": lambda page: page.first,
        "second_cursor": lambda page: page.second,
    },
    {"owner": "owner"},
)
"""
A listing whose pages each hold one page of two connections.
"""


def test_each_page_is_asked_for_by_every_connections_cursor_until_none_has_more():
    """
    The listing goes on while any connection has a next page, asking for it by every
    connection's cursor, and the first request names no cursor.
    """
    answers = RecordedAnswers(
        [
            AttemptedGraphQLRequest(
                {"first": page_info(True, "a"), "second": page_info(False, "b")}
            ),
            AttemptedGraphQLRequest(
                {"first": page_info(False, "c"), "second": page_info(False, "b")}
            ),
        ]
    )

    pages = LISTING.attempt_pages(answers.attempt).pages

    assert len(pages) == 2
    assert [request.variables for request in answers.requests] == [
        {"owner": "owner", "first_cursor": None, "second_cursor": None},
        {"owner": "owner", "first_cursor": "a", "second_cursor": "b"},
    ]


def test_a_refused_page_ends_the_listing_with_the_pages_read_before_it():
    """
    A refusal keeps the pages already read and says what GitHub refused with.
    """
    answers = RecordedAnswers(
        [
            AttemptedGraphQLRequest(
                {"first": page_info(True, "a"), "second": page_info(False, None)}
            ),
            AttemptedGraphQLRequest(refusals=("forbidden",)),
        ]
    )

    attempt = LISTING.attempt_pages(answers.attempt)

    assert (len(attempt.pages), attempt.refusals) == (1, ("forbidden",))
