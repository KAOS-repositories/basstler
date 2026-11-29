"""
A GraphQL query that lists something one page at a time, read to its last page.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Annotated, Any

from pydantic import Field

from basstler.github.client import GitHubWriter
from basstler.github.graphql import GraphQLRequest, GraphQLResponse
from basstler.github.review_models import PageInfo
from basstler.json_model import ValidatedJSONModel

# %% the pages


class ListedPage(ValidatedJSONModel):
    """
    One page of a paged listing.
    """

    page_info: Annotated[PageInfo, Field(alias="pageInfo")]
    """
    Whether another page follows, and the cursor to request it with.
    """


@dataclass(frozen=True)
class GraphQLListing[Page: ListedPage]:
    """
    A query whose ``cursor`` variable names the page to answer.
    """

    query: str
    """
    The GraphQL document.
    """

    read_page: Callable[[dict[str, Any]], Page]
    """
    Reads the page out of what the query answers.
    """

    variables: Mapping[str, str] = field(default_factory=dict)
    """
    The query's variables other than the cursor.
    """

    cursor_variable: str = "cursor"
    """
    The variable the query takes the cursor of the page to answer in.
    """

    def answers(self, github: GitHubWriter) -> Iterator[GraphQLResponse]:
        """
        :return: GitHub's answer for each page, first page first, ending after the last
            page or the first answer reporting errors.
        """
        cursor = None
        while True:
            request = GraphQLRequest(
                query=self.query,
                variables={**self.variables, self.cursor_variable: cursor},
            )
            answer = GraphQLResponse.from_json(github.send(request))
            yield answer
            if answer.errors:
                return
            page_info = self.read_page(answer.result()).page_info
            if not page_info.has_next_page:
                return
            cursor = page_info.end_cursor

    def pages(self, github: GitHubWriter) -> Iterator[Page]:
        """
        :return: Every page, first page first.
        :raises GraphQLErrorsReturned: If GitHub reports errors for a page.
        """
        return (self.read_page(answer.result()) for answer in self.answers(github))
