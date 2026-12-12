"""
Where the live state of the pull requests a plan references is read from.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Any

from basstler.github.account import GitHubAccount
from basstler.github.client import (
    GitHubFullClient,
    GitHubResponse,
    GitHubRestClient,
)
from basstler.github.comparison import Comparison
from basstler.github.constants import MergeableState
from basstler.github.exceptions import GitHubRequestFailed
from basstler.github.graphql_listing import AttemptedGraphQLRequest, GraphQLListing
from basstler.github.issue import AuthoredIssue, IssueListing
from basstler.github.pull_request_models import (
    OpenPullRequestThreadsResult,
    PullRequestReviewState,
)
from basstler.github.pull_request_record import (
    PullRequestField,
    PullRequestHead,
)
from basstler.github.pull_request_state import (
    ForkLineage,
    LivePullRequests,
    PullRequestRecord,
)
from basstler.github.query_documents import GraphQLDocument, QueryVariable
from basstler.github.repository import (
    HasRepository,
    PullRequestReference,
    Repository,
)
from basstler.github.repository_access import GitHubPath, GitHubRepository
from basstler.github.repository_details import RepositoryDetailsRead
from basstler.github.states import RestPullRequestState
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which reports a repository that cannot be read.
"""

READ_ACCESS_STATUSES = frozenset({HTTPStatus.NOT_FOUND, HTTPStatus.FORBIDDEN})
"""
What GitHub answers a token that is not granted a repository.
"""

# %% live pull request state


class PullRequestSource(ABC):
    """
    Where the live state of the pull requests a plan references comes from.
    """

    @abstractmethod
    def pull_request(self, reference: PullRequestReference) -> PullRequestRecord | None:
        """
        :param reference: The pull request to look up.
        :return: Its live state, or ``None`` if the repository has no such pull request.
        """

    @abstractmethod
    def issue_url(self, repository: Repository, number: int) -> str | None:
        """
        :param repository: The repository the issue or pull request is opened on.
        :param number: Its number.
        :return: Its web page, or ``None`` if the repository has no such number.
        """

    def read_failure_of(self, repository: Repository) -> GitHubRequestFailed | None:
        """
        :param repository: A repository a plan's items name.
        :return: The refusal of the token's access to it, or ``None`` if it can be read;
            ``None`` unless the source finds otherwise.
        """
        return None

    def fork_lineage_of(self, repository: Repository) -> ForkLineage | None:
        """
        :param repository: A repository that can be read.
        :return: What it was forked from, or ``None`` if it is not a fork, or the source
            cannot tell.
        """
        return None

    def upstream_pull_requests_of(
        self, fork: Repository, lineage: ForkLineage
    ) -> dict[str, int]:
        """
        :param fork: A repository that can be read and is a fork.
        :param lineage: What it was forked from.
        :return: The number of the open upstream pull request opened from each of its
            branches; none when the source cannot tell.
        """
        return {}

    def open_issues(self, repository: Repository) -> list[AuthoredIssue]:
        """
        :param repository: A repository whose work is ranked.
        :return: Its open issues, pull requests left out.
        """
        return []

    def account(self) -> GitHubAccount | None:
        """
        :return: The account the source reads GitHub with, ``None`` when the source
            cannot tell.
        """
        return None

    def live_pull_requests_of(
        self, references: Iterable[PullRequestReference]
    ) -> LivePullRequests:
        """
        :param references: The pull requests to read.
        :return: The live state of each of them, and why each repository that cannot be
            read cannot be; a number the repository does not have is left out.
        """
        live_pull_requests = LivePullRequests()
        for reference in references:
            failure = self.read_failure_of(reference.repository)
            if failure is not None:
                live_pull_requests.read_failures[reference.repository] = failure
                continue
            repository = str(reference.repository)
            lineage = self.fork_lineage_of(reference.repository)
            if (
                lineage is not None
                and repository not in live_pull_requests.fork_lineages
            ):
                live_pull_requests.fork_lineages[repository] = lineage
                live_pull_requests.upstream_pull_requests[repository] = (
                    self.upstream_pull_requests_of(reference.repository, lineage)
                )
            record = self.pull_request(reference)
            if record is not None:
                live_pull_requests.pull_requests_by_repository.setdefault(
                    str(reference.repository), {}
                )[str(reference.number)] = record
        return live_pull_requests


@dataclass
class GitHubPullRequestSource(PullRequestSource):
    """
    Pull request state read from the GitHub REST API, once per repository.

    A repository's pull requests are listed in bulk on first use and kept, so a site
    covering many plans costs a handful of requests rather than one per item, unless
    :attr:`lists_pull_requests` is off. A number not listed is read on its own. A
    repository whose details cannot be read is not listed.
    """

    client: GitHubFullClient
    """
    How the requests reach GitHub.
    """

    repository_details: dict[Repository, GitHubResponse] = field(default_factory=dict)
    """
    The answer to the read of each repository's details asked about so far.
    """

    listed_repositories: set[Repository] = field(default_factory=set)
    """
    Every repository whose pull requests have been listed into :attr:`pull_requests`.
    """

    pull_requests: dict[PullRequestReference, PullRequestRecord] = field(
        default_factory=dict
    )
    """
    Every pull request read so far, listed or read on its own.
    """

    reads_check_states: bool = True
    """
    Whether the check state of an open pull request is read; off, it stays unknown.
    """

    reads_mergeable_states: bool = False
    """
    Whether the mergeable state of an open pull request out of draft is read, which
    takes a request of its own; off, it stays unknown.
    """

    reads_upstream_pull_requests: bool = True
    """
    Whether a fork's upstream is listed for the open pull requests opened from the
    fork's branches; off, none are found and the upstream is never called.
    """

    reads_changed_line_counts: bool = False
    """
    Whether the lines an open pull request changes are read, which takes a request of
    its own; off, they stay unknown.
    """

    reads_review_threads: bool = False
    """
    Whether the unresolved review threads of open pull requests are read, a listing per
    repository; off, they stay unknown.
    """

    own_reads: dict[PullRequestReference, PullRequestRecord | None] = field(
        default_factory=dict
    )
    """
    Every pull request read on its own so far, ``None`` for one that cannot be read.
    """

    review_states: dict[
        Repository, dict[PullRequestReference, PullRequestReviewState]
    ] = field(default_factory=dict)
    """
    The reviews and review threads of each open pull request, by the repository listed
    for them.
    """

    lists_pull_requests: bool = True
    """
    Whether a repository's pull requests are listed in bulk on first use; off, each is
    read on its own.
    """

    @classmethod
    def from_environment(
        cls,
        reads_check_states: bool = True,
        reads_mergeable_states: bool = False,
        reads_upstream_pull_requests: bool = True,
        lists_pull_requests: bool = True,
        reads_changed_line_counts: bool = False,
        reads_review_threads: bool = False,
    ) -> GitHubPullRequestSource:
        """
        :param reads_check_states: Whether open pull requests' check states are read.
        :param reads_mergeable_states: Whether open pull requests' mergeable states are
            read.
        :param reads_upstream_pull_requests: Whether a fork's upstream pull requests are
            read.
        :param lists_pull_requests: Whether a repository's pull requests are listed in
            bulk.
        :param reads_changed_line_counts: Whether open pull requests' changed lines are
            read.
        :param reads_review_threads: Whether open pull requests' review threads are
            read.
        :return: A source authenticating with whichever credential the environment
            carries.
        """
        return cls(
            client=GitHubRestClient(),
            reads_check_states=reads_check_states,
            reads_mergeable_states=reads_mergeable_states,
            reads_upstream_pull_requests=reads_upstream_pull_requests,
            reads_changed_line_counts=reads_changed_line_counts,
            reads_review_threads=reads_review_threads,
            lists_pull_requests=lists_pull_requests,
        )

    def client_for(self, repository: Repository) -> GitHubRepository:
        """
        :param repository: The repository to call.
        :return: A client for it.
        """
        return GitHubRepository(repository, self.client)

    def read_failure_of(self, repository: Repository) -> GitHubRequestFailed | None:
        """
        See :meth:`PullRequestSource.read_failure_of`: the refusal of the repository's
        details, asked once and reported when refused.

        :raises GitHubCallFailed: If the read fails other than by a refused access.
        """
        if repository in self.repository_details:
            return self.repository_details[repository].failure
        details = self.client.attempt_get(f"/{repository.api_path}")
        failure = details.failure
        if failure is not None and not (
            isinstance(failure, GitHubRequestFailed)
            and failure.status in READ_ACCESS_STATUSES
        ):
            raise failure
        self.repository_details[repository] = details
        if failure is not None:
            logger.warning(
                f"cannot read {repository}, so its pull requests are left out: "
                f"{failure.error_message()}"
            )
        return failure

    def fork_lineage_of(self, repository: Repository) -> ForkLineage | None:
        if self.read_failure_of(repository) is not None:
            return None
        return (
            RepositoryDetailsRead(repository)
            .parse(self.repository_details[repository].body)
            .lineage
        )

    def upstream_pull_requests_of(
        self, fork: Repository, lineage: ForkLineage
    ) -> dict[str, int]:
        if not self.reads_upstream_pull_requests:
            return {}
        return PullRequestHead.numbers_by_branch(
            self.client_for(lineage.upstream_repository).open_pull_requests(),
            fork.full_name,
        )

    def pull_request(self, reference: PullRequestReference) -> PullRequestRecord | None:
        record = self.listed_or_read(reference)
        if record is None:
            return None
        if self.reads_check_states and record.has_unread_checks:
            record.check_state = self.client_for(reference.repository).check_state(
                record.head_commit
            )
        if self.reads_mergeable_states and record.has_unread_mergeable_state:
            record.mergeable_state = self.mergeable_state(reference)
        if self.reads_changed_line_counts and record.is_open:
            record.changed_line_count = self.changed_line_count(reference)
        if self.reads_review_threads and record.is_open:
            self.read_review_state_into(record, reference)
        if record.landed_upstream is None:
            record.landed_upstream = self.landed_upstream(reference.repository, record)
        return record

    def mergeable_state(self, reference: PullRequestReference) -> MergeableState | None:
        """
        :param reference: An open pull request.
        :return: What reading it on its own says about its conflicts - a listing leaves
            that out - or ``None`` when it cannot be read or GitHub reports none.
        """
        own_read = self.read_on_its_own(reference)
        return None if own_read is None else own_read.mergeable_state

    def changed_line_count(self, reference: PullRequestReference) -> int | None:
        """
        :param reference: An open pull request.
        :return: How many lines reading it on its own says it adds and deletes - a
            listing leaves that out - or ``None`` when it cannot be read.
        """
        own_read = self.read_on_its_own(reference)
        return None if own_read is None else own_read.changed_line_count

    def read_on_its_own(
        self, reference: PullRequestReference
    ) -> PullRequestRecord | None:
        """
        :param reference: A pull request.
        :return: It as GitHub answers a read of it alone, asked once, or ``None`` when
            it cannot be read.
        """
        if reference not in self.own_reads:
            api_record = self.read_if_present(
                f"/{reference.repository.pull_request_path(reference.number)}"
            )
            self.own_reads[reference] = (
                None if api_record is None else PullRequestRecord.from_api(api_record)
            )
        return self.own_reads[reference]

    def read_review_state_into(
        self, record: PullRequestRecord, reference: PullRequestReference
    ) -> None:
        """
        Fill in how many reviews an open pull request has and how many of its review
        threads are unresolved; both stay unread when GitHub refused to list them.

        :param record: The pull request's record.
        :param reference: The pull request, of a repository that can be read.
        """
        repository = reference.repository
        if repository not in self.review_states:
            self.review_states[repository] = self.list_review_states_of(repository)
        review_state = self.review_states[repository].get(reference)
        if review_state is None:
            return
        record.review_count = review_state.review_count
        record.unresolved_review_thread_count = review_state.unresolved_count

    def list_review_states_of(
        self, repository: Repository
    ) -> dict[PullRequestReference, PullRequestReviewState]:
        """
        :param repository: A repository that can be read.
        :return: The reviews and review threads of each of its open pull requests; a
            page GitHub refuses is left out, which is reported.
        """
        listing = GraphQLListing(
            GraphQLDocument.OPEN_PULL_REQUEST_THREADS.read(),
            lambda result: (
                OpenPullRequestThreadsResult.from_json(
                    result, HasRepository(repository)
                ).page
            ),
            {QueryVariable.PULL_REQUEST_CURSOR: lambda page: page.page_info},
            {
                QueryVariable.OWNER: repository.owner,
                QueryVariable.NAME: repository.name,
            },
        )
        attempt = listing.attempt_pages(
            lambda request: AttemptedGraphQLRequest.send(self.client, request)
        )
        if attempt.refusals:
            logger.warning(
                f"cannot list the review threads of {repository}'s open pull "
                f"requests, so they stay unknown: {'; '.join(attempt.refusals)}"
            )
        return {
            pull_request.reference: pull_request
            for page in attempt.pages
            for pull_request in page.pull_requests
        }

    def landed_upstream(
        self, repository: Repository, record: PullRequestRecord
    ) -> bool | None:
        """
        Ask GitHub whether an open pull request's work is already in the upstream.

        :param repository: The repository the pull request is opened on.
        :param record: The pull request.
        :return: Whether every commit of its head is in the upstream's default branch
            and it has a commit beyond its own base, which a branch with nothing of its
            own does not; ``None`` when that is not asked of it, or GitHub cannot say.
        """
        lineage = self.fork_lineage_of(repository)
        if (
            lineage is None
            or record.state is not RestPullRequestState.OPEN
            or record.head_commit is None
            or record.base is None
        ):
            return None
        in_upstream = self.comparison(
            repository,
            f"{lineage.upstream_repository.owner}:{lineage.upstream_default_branch}",
            record.head_commit,
        )
        if in_upstream is None:
            return None
        if not in_upstream.head_is_contained_in_base:
            return False
        beyond_base = self.comparison(repository, record.base, record.head_commit)
        if beyond_base is None:
            return None
        return beyond_base.ahead_by > 0

    def comparison(
        self, repository: Repository, base: str, head: str
    ) -> Comparison | None:
        """
        :param repository: The repository holding the head.
        :param base: What the head is compared with.
        :param head: The commit compared.
        :return: GitHub's comparison, ``None`` when it cannot be read, which is
            reported.
        """
        path = f"/{repository.compare_path(base)}...{head}"
        answer = self.client.attempt_get(path)
        if answer.failure is not None:
            logger.warning(
                f"cannot compare {head} with {base} in {repository} ({path}), so it "
                f"is not known whether its pull request has landed: "
                f"{answer.failure.error_message()}"
            )
            return None
        return Comparison.from_json(answer.body)

    def listed_or_read(
        self, reference: PullRequestReference
    ) -> PullRequestRecord | None:
        """
        :param reference: The pull request to look up.
        :return: Its state as its repository's listing gave it, read on its own when the
            listing missed it or nothing is listed, or ``None`` if the repository has no
            such pull request or cannot be read.
        """
        if self.read_failure_of(reference.repository) is not None:
            return None
        if self.lists_pull_requests:
            self.list_pull_requests_of(reference.repository)
        if reference not in self.pull_requests:
            api_record = self.read_if_present(
                f"/{reference.repository.pull_request_path(reference.number)}"
            )
            if api_record is None:
                return None
            self.pull_requests[reference] = PullRequestRecord.from_api(api_record)
        return self.pull_requests[reference]

    def issue_url(self, repository: Repository, number: int) -> str | None:
        """
        See :meth:`PullRequestSource.issue_url`; ``None`` also when the repository
        cannot be read.
        """
        if self.read_failure_of(repository) is not None:
            return None
        api_record = self.read_if_present(f"/{repository.issue_path(number)}")
        if api_record is None:
            return None
        return PullRequestField.HTML_URL.read(api_record, number)

    def open_issues(self, repository: Repository) -> list[AuthoredIssue]:
        """
        See :meth:`PullRequestSource.open_issues`.

        A repository that cannot be read or refuses the listing, as one without issues
        does, gives none, which is reported.
        """
        if self.read_failure_of(repository) is not None:
            return []
        listing_path = f"/{repository.issue_listing_path(IssueListing().query)}"
        refusal = self.client.attempt_get(listing_path).failure
        if refusal is not None:
            logger.warning(
                f"cannot list the issues of {repository}, so they are left out: "
                f"{refusal.error_message()}"
            )
            return []
        listed = map(AuthoredIssue.from_json, self.client.get_entries(listing_path))
        return [issue for issue in listed if issue.pull_request_links is None]

    def account(self) -> GitHubAccount | None:
        """
        See :meth:`PullRequestSource.account`.

        A credential GitHub names no account for, as an Actions token is, is reported.
        """
        answer = self.client.attempt_get(str(GitHubPath.AUTHENTICATED_USER))
        if answer.failure is not None:
            logger.warning(
                "cannot tell which account reads GitHub, so no issue counts as "
                f"assigned to you: {answer.failure.error_message()}"
            )
            return None
        return GitHubAccount.from_json(answer.body)

    def list_pull_requests_of(self, repository: Repository) -> None:
        """
        Read every pull request on a repository into :attr:`pull_requests`, once.

        :param repository: The repository to list.
        """
        if repository in self.listed_repositories:
            return
        for api_record in self.client_for(repository).all_pull_requests():
            number = PullRequestField.NUMBER.read(api_record)
            self.pull_requests[PullRequestReference(repository, number)] = (
                PullRequestRecord.from_api(api_record)
            )
        self.listed_repositories.add(repository)

    def read_if_present(self, path: str) -> Mapping[str, Any] | None:
        """
        Make one read, treating an absent resource as an answer rather than a failure.

        :param path: The resource's REST path.
        :return: The response, or ``None`` if the API answered that it does not exist.
        :raises GitHubRequestFailed: If the API refused the read for any other reason.
        """
        answer = self.client.attempt_get(path)
        if (
            isinstance(answer.failure, GitHubRequestFailed)
            and answer.failure.status == HTTPStatus.NOT_FOUND
        ):
            return None
        return answer.raise_if_failed()
