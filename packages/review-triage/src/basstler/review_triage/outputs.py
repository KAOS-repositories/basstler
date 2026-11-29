"""
Where a triage goes once it is made: the interface every output implements, and the
built-in outputs.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Annotated

from pydantic import Field

from basstler.class_property import classproperty
from basstler.github.client import GitHubWriter
from basstler.github.exceptions import GraphQLErrorsReturned
from basstler.github.graphql import GraphQLRequest
from basstler.github.graphql_listing import AttemptedGraphQLRequest, GraphQLListing
from basstler.github.review_models import PageInfo
from basstler.json_model import ValidatedJSONModel
from basstler.review_triage.locations import ReviewTriageLocation
from basstler.render_common import TemplatePage
from basstler.review_triage.declaration import TriageDeclaration
from basstler.review_triage.exceptions import PullRequestHeadMoved
from basstler.review_triage.triage import TriageOutcome
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which the Markdown report prints through.
"""

# %% the interface


class TriageOutput(ABC):
    """
    Delivers a triage outcome somewhere.
    """

    @abstractmethod
    def publish(self, outcome: TriageOutcome) -> None:
        """
        :param outcome: The triaged pull request.
        """


# %% the Markdown report


class MarkdownReport(TriageOutput, TemplatePage):
    """
    Prints the triage as a Markdown report to standard output.
    """

    @classproperty
    def template(cls) -> str:
        return ReviewTriageLocation.REPORT_TEMPLATE.name

    def render(self, outcome: TriageOutcome) -> str:
        """
        :param outcome: The triaged pull request.
        :return: The report.
        """
        return self.render_template(
            outcome=outcome, declaration_marker=TriageDeclaration.marker
        )

    def publish(self, outcome: TriageOutcome) -> None:
        logger.info(self.render(outcome))


# %% marking files viewed


class PullRequestVariables(ValidatedJSONModel):
    """
    The variables of a GraphQL document about one pull request.
    """

    pull_request_node_identifier: Annotated[str, Field(alias="pullRequestId")]
    """
    What GitHub's GraphQL API identifies the pull request by.
    """


class ViewedFile(PullRequestVariables):
    """
    The variables of the mutation marking one file of a pull request viewed.
    """

    path: PurePosixPath
    """
    The file's path in the pull request's head commit, which GitHub separates with
    forward slashes on every platform.
    """


class FilesPageVariable(StrEnum):
    """
    The paging variables of the query reading one page of a pull request's files.
    """

    CURSOR = "after"
    """
    The cursor of the page before, ``None`` for the first page.
    """


class FilesPageRequest(PullRequestVariables):
    """
    The variables of the query reading one page of a pull request's files.
    """

    cursor: Annotated[str | None, Field(alias=FilesPageVariable.CURSOR)] = None
    """
    The cursor of the page before, ``None`` for the first page.
    """


class ListedFile(ValidatedJSONModel):
    """
    One file GitHub lists in a pull request.
    """

    path: PurePosixPath
    """
    The file's path in the pull request's head commit.
    """


class ListedFilesPage(ValidatedJSONModel):
    """
    One page of the files GitHub lists in a pull request.
    """

    files: Annotated[tuple[ListedFile, ...], Field(alias="nodes")]
    """
    The files on this page.
    """

    page_info: Annotated[PageInfo, Field(alias="pageInfo")]
    """
    Whether another page follows, and the cursor to request it with.
    """


class ListedPullRequest(ValidatedJSONModel):
    """
    A pull request as GitHub lists its files, at its head commit now.
    """

    head_commit: Annotated[str, Field(alias="headRefOid")]
    """
    The commit its head branch points at.
    """

    files: ListedFilesPage
    """
    One page of the files it changes.
    """


class ListedFilesAnswer(ValidatedJSONModel):
    """
    The result of the query reading one page of a pull request's files.
    """

    pull_request: Annotated[ListedPullRequest, Field(alias="node")]
    """
    The pull request the query names.
    """


@dataclass(frozen=True)
class ViewedMarking(TriageOutput):
    """
    Marks every mechanical file GitHub lists in the pull request viewed, for the account
    whose credential the writer sends.

    :raises PullRequestHeadMoved: Before marking any file, if the pull request was
        pushed to since it was triaged.
    :raises GraphQLErrorsReturned: When GitHub refuses a request.
    """

    github: GitHubWriter
    """
    The writer the requests are sent through.
    """

    def publish(self, outcome: TriageOutcome) -> None:
        refusals = self.refusals(outcome)
        if refusals:
            raise GraphQLErrorsReturned(refusals)

    def refusals(self, outcome: TriageOutcome) -> tuple[str, ...]:
        """
        Mark the mechanical files GitHub lists viewed, stopping at the first refusal.

        :param outcome: The triaged pull request.
        :return: What GitHub refused with, empty once every listed file is marked.
        :raises PullRequestHeadMoved: If its head commit is no longer the triaged one.
        """
        listing = self.listed_paths(outcome)
        if listing.refusals:
            return listing.refusals
        mechanical = [file.change.path for file in outcome.mechanical_files]
        unlisted = [path for path in mechanical if path not in listing.result]
        if unlisted:
            logger.warning(
                "Not marked viewed, as GitHub does not list them in pull request "
                f"{outcome.pull_request.number}: {', '.join(map(str, unlisted))}"
            )
        document = TextFile(ReviewTriageLocation.MARK_FILE_AS_VIEWED).read()
        for path in mechanical:
            if path not in listing.result:
                continue
            variables = ViewedFile(outcome.pull_request.node_identifier, path)
            marking = AttemptedGraphQLRequest.send(
                self.github, GraphQLRequest(document, variables.to_json())
            )
            if marking.refusals:
                return marking.refusals
        return ()

    def listed_paths(self, outcome: TriageOutcome) -> AttemptedGraphQLRequest:
        """
        :param outcome: A triaged pull request.
        :return: The paths of every file GitHub lists in it, as a frozen set.
        :raises PullRequestHeadMoved: If its head commit is no longer the triaged one.
        """
        listing = GraphQLListing(
            TextFile(ReviewTriageLocation.PULL_REQUEST_FILES).read(),
            lambda result: ListedFilesAnswer.from_json(result).pull_request,
            {FilesPageVariable.CURSOR: lambda page: page.files.page_info},
            FilesPageRequest(outcome.pull_request.node_identifier).to_json(),
        )
        attempt = listing.attempt_pages(
            lambda request: AttemptedGraphQLRequest.send(self.github, request)
        )
        if attempt.refusals:
            return AttemptedGraphQLRequest(refusals=attempt.refusals)
        moved = next(
            (
                page
                for page in attempt.pages
                if page.head_commit != outcome.pull_request.head.commit
            ),
            None,
        )
        if moved is not None:
            raise PullRequestHeadMoved(
                outcome.pull_request.number,
                outcome.pull_request.head.commit,
                moved.head_commit,
            )
        return AttemptedGraphQLRequest(
            frozenset(file.path for page in attempt.pages for file in page.files.files)
        )
