"""
Tests for basstler.upstream_reviews's data parsing, check reading, failure-log excerpting,
thread pagination, pull request resolution, report rendering, and the gh-backed client.
"""

from __future__ import annotations

import dataclasses
import inspect
import json
import os
import shutil
import stat
from enum import StrEnum
from pathlib import Path

import pytest
from krrood.exceptions import DataclassException
from pydantic import ValidationError

from basstler.github.exceptions import GraphQLErrorsReturned, UpstreamReadError
from basstler.github.graphql import GraphQLRequest
from basstler.github.pull_request_models import (
    CheckResult,
    CheckStatus,
    GraphQLCheckStatus,
    UpstreamPullRequestSnapshot,
)
from basstler.github.query_documents import QueryVariable
from basstler.github.repository import Repository
from basstler.github.rest_models import AnnotationLevel, CheckRunAnnotation
from basstler.github.review_models import (
    PageInfo,
    ReviewThread,
    ThreadMarker,
)
from basstler.github.stack_configuration import CommittedStackConfiguration
from basstler.github.states import CheckOutcome, CombinedCheckState, ReviewState
from basstler.json_model import JSONModel
from basstler.locations import ProjectLocation
from basstler.upstream_reviews.__main__ import (
    main,
    resolve_upstream_repository,
)
from basstler.upstream_reviews.clients import (
    GitHubCommandLineClient,
)
from basstler.upstream_reviews.exceptions import (
    GitHubCommandFailed,
    UpstreamPullRequestNotFound,
)
from basstler.upstream_reviews.failure_logs import (
    FailedJob,
    FailureLog,
    FailureLogReader,
    FailureLogSource,
    LogFormatting,
    LogMarker,
)
from basstler.upstream_reviews.readers import (
    ReadSource,
    UpstreamPullRequestReader,
)
from basstler.upstream_reviews.report import (
    ReportText,
    UpstreamPullRequestReport,
)
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.executable_stubs import NEEDS_SCRIPT_AS_EXECUTABLE
from basstler_testing.upstream_reviews.replay import (
    RecordedCall,
    RecordedJobLog,
    RecordedResponse,
    ReplayingClient,
    ReplayingJobOutputReader,
)


class Example(StrEnum):
    """
    The identities the recorded responses were built around.
    """

    UPSTREAM_OWNER = "example-upstream"
    UPSTREAM_NAME = "example-repo"
    FORK_OWNER = "example-fork-owner"
    FOREIGN_OWNER = "another-contributor"
    BRANCH = "some-branch"
    UNPROMOTED_BRANCH = "never-promoted"


class ThreadIdentifier(StrEnum):
    """
    The review threads the recorded responses carry.
    """

    RESOLVED = "THREAD_RESOLVED"
    UNRESOLVED_MIDDLE = "THREAD_UNRESOLVED_MIDDLE"
    UNRESOLVED_OUTDATED = "THREAD_UNRESOLVED_OUTDATED"


class RecordedCheck(StrEnum):
    """
    The checks the recorded pull request carries, named by what each one shows.
    """

    PASSING = "test (krrood)"
    FAILING = "test (robokudo)"
    UNFINISHED = "test (coraplex)"
    LEGACY = "continuous-integration/legacy"


class RecordedCheckOutput(StrEnum):
    """
    Where the recorded checks link their own output, keyed as :class:`RecordedCheck`.
    """

    FAILING = "https://github.com/example-upstream/example-repo/actions/runs/1/job/22"


class ThreadCursor(StrEnum):
    """
    The cursors the recorded pages hand back.
    """

    PAGE_ONE = "CURSOR_PAGE_ONE"


class ReviewCursor(StrEnum):
    """
    The cursors the recorded pages hand back for their reviews.
    """

    PAGE_ONE = "REVIEWS_CURSOR_PAGE_ONE"


class Reviewer(StrEnum):
    """
    Who submitted the recorded reviews, one review on each page.
    """

    ON_PAGE_ONE = "first-reviewer"
    ON_PAGE_TWO = "second-reviewer"


class StubEnvironmentVariable(StrEnum):
    """
    The knobs the ``gh`` stub reads.
    """

    GRAPHQL_JSON = "STUB_GH_GRAPHQL_JSON"
    JOB_LOG = "STUB_GH_JOB_LOG"
    EXIT_CODE = "STUB_GH_EXIT_CODE"
    CALL_LOG = "STUB_GH_CALL_LOG"
    REST_JSON = "STUB_GH_REST_JSON"
    TOKEN_LOG = "STUB_GH_TOKEN_LOG"


UPSTREAM = Repository(Example.UPSTREAM_OWNER, Example.UPSTREAM_NAME)
RECORDED_PULL_REQUEST_NUMBER = 513
GRAPHQL_ERROR_MESSAGE = "Could not resolve to a Repository"
RECORDED_JOB_IDENTIFIER = 105780443397
UPSTREAM_SETTING_TEMPLATE = 'upstream_repository = "{repository}"\n'


def make_reader(client: ReplayingClient) -> UpstreamPullRequestReader:
    """
    Build a reader wired to *client* and the recorded upstream.

    :param client: The client to replay responses from.
    :return: The reader under test.
    """
    return UpstreamPullRequestReader(client, UPSTREAM, Example.FORK_OWNER)


def recorded_thread(
    fixture: RecordedResponse, identifier: ThreadIdentifier
) -> ReviewThread:
    """
    Read one recorded review thread by its identifier.

    Reaches it through the same model the production code parses into, so a test names
    attributes rather than indexing the raw data.

    :param fixture: The fixture to read.
    :param identifier: The thread to find.
    :return: The recorded thread.
    :raises KeyError: If the fixture carries no such thread.
    """
    for thread in fixture.recorded(UPSTREAM).pull_request.review_threads.threads:
        if thread.identifier == identifier:
            return thread
    raise KeyError(identifier)


# %% the reading contract


def test_a_model_that_declares_no_reader_cannot_be_built():
    class ModelMissingItsReader(JSONModel):
        """Stands in for a model that forgot the reader every model owes."""

    with pytest.raises(TypeError):
        ModelMissingItsReader()


# %% data parsing


def test_a_thread_maps_each_field_to_its_own_attribute(paginated_client):
    """Pins the mapping itself, with values stated here rather than read back
    through the parser under test - the one assertion that has to restate them."""
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    parsed = snapshot.thread(ThreadIdentifier.RESOLVED)
    assert parsed.is_resolved is True
    assert parsed.is_outdated is False
    assert parsed.line == 1031
    assert parsed.comments[0].database_identifier == 3728009027


def test_every_recorded_thread_survives_the_read_unchanged(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    assert snapshot.thread(ThreadIdentifier.RESOLVED) == recorded_thread(
        RecordedResponse.PULL_REQUEST_PAGE_ONE, ThreadIdentifier.RESOLVED
    )
    assert snapshot.thread(ThreadIdentifier.UNRESOLVED_OUTDATED) == recorded_thread(
        RecordedResponse.PULL_REQUEST_PAGE_TWO, ThreadIdentifier.UNRESOLVED_OUTDATED
    )


def test_the_snapshot_identifies_the_pull_request_it_read(paginated_client):
    """
    The snapshot carries the pull request it read and its title.
    """
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    recorded = RecordedResponse.PULL_REQUEST_PAGE_ONE.recorded(UPSTREAM).pull_request
    assert snapshot.reference == recorded.reference
    assert snapshot.title == recorded.title


def test_a_thread_keeps_every_comment_in_order(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    recorded = recorded_thread(
        RecordedResponse.PULL_REQUEST_PAGE_ONE, ThreadIdentifier.UNRESOLVED_MIDDLE
    )
    parsed = snapshot.thread(ThreadIdentifier.UNRESOLVED_MIDDLE)
    assert [comment.author for comment in parsed.comments] == [
        comment.author for comment in recorded.comments
    ]


def test_reviews_are_parsed_with_their_state(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    assert [review.state for review in snapshot.reviews] == [
        ReviewState.CHANGES_REQUESTED,
        ReviewState.COMMENTED,
    ]


def test_a_thread_on_an_outdated_hunk_has_no_line(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    outdated = snapshot.thread(ThreadIdentifier.UNRESOLVED_OUTDATED)
    assert outdated.markers == [ThreadMarker.OUTDATED]
    assert outdated.line is None
    assert outdated.location == outdated.path


def test_a_thread_anchored_to_a_line_is_located_by_it(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    anchored = snapshot.thread(ThreadIdentifier.UNRESOLVED_MIDDLE)
    assert anchored.location == f"{anchored.path}:{anchored.line}"


# %% the models a response is parsed into


def test_a_pull_request_reads_its_checks_off_its_head_commit():
    pull_request = RecordedResponse.PULL_REQUEST_PAGE_TWO.recorded(
        UPSTREAM
    ).pull_request

    [head] = pull_request.commits

    assert pull_request.checks == head.commit.checks
    assert pull_request.checks.state is CombinedCheckState.FAILURE


def test_a_pull_request_listing_no_commits_has_no_checks():
    """
    A pull request whose commit list is empty has no checks.
    """
    recorded = RecordedResponse.PULL_REQUEST_PAGE_TWO.recorded(UPSTREAM).pull_request

    assert dataclasses.replace(recorded, commits=[]).checks is None


def test_a_thread_page_reads_its_cursor_from_its_page_info():
    page = RecordedResponse.PULL_REQUEST_PAGE_ONE.recorded(
        UPSTREAM
    ).pull_request.review_threads

    assert page.page_info == PageInfo(
        has_next_page=True, end_cursor=ThreadCursor.PAGE_ONE
    )


def test_the_snapshot_is_assembled_from_the_parsed_pull_request():
    pull_request = RecordedResponse.PULL_REQUEST_PAGE_TWO.recorded(
        UPSTREAM
    ).pull_request

    snapshot = UpstreamPullRequestSnapshot.assemble(
        pull_request,
        pull_request.review_threads.threads,
        pull_request.reviews.reviews,
    )

    assert snapshot.reference == pull_request.reference
    assert snapshot.reviews == pull_request.reviews.reviews
    assert snapshot.threads == pull_request.review_threads.threads
    assert snapshot.checks == pull_request.checks


# %% checks


@pytest.fixture
def current_checks(paginated_client) -> CheckStatus:
    """:return: The checks of the recorded pull request."""
    return (
        make_reader(paginated_client)
        .read_current_state(RECORDED_PULL_REQUEST_NUMBER)
        .checks
    )


def test_the_combined_state_is_read_rather_than_recomputed(current_checks):
    """The recorded combined state says failure while a check is still pending, which a
    verdict recomputed from the worst outcome would not say."""
    assert current_checks.state is CombinedCheckState.FAILURE


def test_every_recorded_check_is_read(current_checks):
    assert [result.name for result in current_checks.results] == list(RecordedCheck)


def test_a_finished_check_run_carries_its_conclusion(current_checks):
    [failed] = [
        result
        for result in current_checks.results
        if result.outcome is CheckOutcome.FAILURE
    ]

    assert failed.name == RecordedCheck.FAILING


def test_a_check_run_links_to_its_own_output(current_checks):
    [failed] = [
        result
        for result in current_checks.results
        if result.name == RecordedCheck.FAILING
    ]

    assert failed.target_url == RecordedCheckOutput.FAILING


def test_an_unfinished_check_run_reads_as_pending(current_checks):
    [pending] = [
        result
        for result in current_checks.results
        if result.name == RecordedCheck.UNFINISHED
    ]

    assert pending.outcome is CheckOutcome.PENDING


def test_a_status_context_is_read_alongside_the_check_runs(current_checks):
    [legacy] = [
        result
        for result in current_checks.results
        if result.name == RecordedCheck.LEGACY
    ]

    assert legacy.outcome is CheckOutcome.ERROR


def test_only_the_checks_that_did_not_pass_are_unsuccessful(current_checks):
    assert [result.name for result in current_checks.unsuccessful] == [
        RecordedCheck.FAILING,
        RecordedCheck.UNFINISHED,
        RecordedCheck.LEGACY,
    ]


def test_a_check_of_a_graphql_type_no_model_reads_is_rejected():
    """
    A check whose GraphQL type names neither shape a check comes in is
    refused.
    """
    context_of_a_new_type = {
        "__typename": "NewShape",
        "name": "lint",
        "conclusion": "SUCCESS",
        "detailsUrl": "https://example.org/lint",
    }

    with pytest.raises(ValidationError):
        GraphQLCheckStatus.from_json(
            {"state": "SUCCESS", "contexts": {"nodes": [context_of_a_new_type]}}
        )


def test_a_check_run_is_read_only_from_a_check_run_s_keys():
    """
    A check tagged as a check run that carries a status's keys is refused.
    """
    check_run_with_status_keys = {
        "__typename": "CheckRun",
        "name": "lint",
        "state": "SUCCESS",
        "targetUrl": "https://example.org/lint",
    }

    with pytest.raises(ValidationError):
        GraphQLCheckStatus.from_json(
            {"state": "SUCCESS", "contexts": {"nodes": [check_run_with_status_keys]}}
        )


def test_a_head_commit_nothing_reported_against_has_no_checks():
    client = ReplayingClient([RecordedResponse.PULL_REQUEST_WITHOUT_CHECKS.load()])

    current_state = make_reader(client).read_current_state(RECORDED_PULL_REQUEST_NUMBER)

    assert current_state.checks is None


# %% thread pagination


def test_both_pages_are_merged_into_one_snapshot(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    assert [thread.identifier for thread in snapshot.threads] == [
        ThreadIdentifier.RESOLVED,
        ThreadIdentifier.UNRESOLVED_MIDDLE,
        ThreadIdentifier.UNRESOLVED_OUTDATED,
    ]


def test_the_second_request_carries_the_first_pages_cursor(paginated_client):
    make_reader(paginated_client).read_current_state(RECORDED_PULL_REQUEST_NUMBER)

    assert len(paginated_client.calls) == 2
    assert paginated_client.calls[0].variables[QueryVariable.THREAD_CURSOR] is None
    assert (
        paginated_client.calls[1].variables[QueryVariable.THREAD_CURSOR]
        == ThreadCursor.PAGE_ONE
    )


def test_paging_stops_once_a_page_reports_no_successor(paginated_client):
    make_reader(paginated_client).read_current_state(RECORDED_PULL_REQUEST_NUMBER)

    assert paginated_client.responses == []


# %% review pagination


def test_reviews_are_read_from_every_page(paginated_client):
    """
    A pull request with more reviews than one page holds keeps its newest ones.
    """
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    assert [review.author.login for review in snapshot.reviews] == [
        Reviewer.ON_PAGE_ONE,
        Reviewer.ON_PAGE_TWO,
    ]


def test_the_second_request_carries_the_first_pages_review_cursor(paginated_client):
    make_reader(paginated_client).read_current_state(RECORDED_PULL_REQUEST_NUMBER)

    assert paginated_client.calls[0].variables[QueryVariable.REVIEW_CURSOR] is None
    assert (
        paginated_client.calls[1].variables[QueryVariable.REVIEW_CURSOR]
        == ReviewCursor.PAGE_ONE
    )


def test_paging_goes_on_while_only_the_reviews_have_a_next_page():
    """
    The threads may fit on one page while the reviews do not.
    """
    first_page = RecordedResponse.PULL_REQUEST_PAGE_ONE.load()
    first_page["repository"]["pullRequest"]["reviewThreads"]["pageInfo"][
        "hasNextPage"
    ] = False
    client = ReplayingClient(
        [first_page, RecordedResponse.PULL_REQUEST_PAGE_TWO.load()]
    )

    snapshot = make_reader(client).read_current_state(RECORDED_PULL_REQUEST_NUMBER)

    assert client.responses == []
    assert [review.author.login for review in snapshot.reviews] == [
        Reviewer.ON_PAGE_ONE,
        Reviewer.ON_PAGE_TWO,
    ]


# %% the reviews section


def test_the_report_lists_a_review_that_says_something(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    rendered = UpstreamPullRequestReport(snapshot).render()

    assert f"- **{Reviewer.ON_PAGE_ONE}** — " in rendered


def test_the_report_counts_a_review_without_a_body_instead_of_listing_it(
    paginated_client,
):
    """
    Every inline reply files a review with no body; listing them buries the one that
    says something.
    """
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    report = UpstreamPullRequestReport(snapshot)

    assert f"- **{Reviewer.ON_PAGE_TWO}** — " not in report.render()
    assert report.silent_review_count == 1


def test_every_line_of_a_review_body_is_quoted(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )
    review = snapshot.reviews[0]
    lines_of_the_body = ("What about the rotation?", "And the vector?")
    multi_line_review = dataclasses.replace(review, body="\n".join(lines_of_the_body))

    rendered = UpstreamPullRequestReport(
        dataclasses.replace(snapshot, reviews=[multi_line_review])
    ).render()

    for line in lines_of_the_body:
        assert f"  > {line}" in rendered.splitlines()


# %% resolved filtering


def test_resolved_threads_are_excluded_by_default(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    assert [thread.identifier for thread in snapshot.unresolved_threads] == [
        ThreadIdentifier.UNRESOLVED_MIDDLE,
        ThreadIdentifier.UNRESOLVED_OUTDATED,
    ]


def test_the_report_omits_a_resolved_thread(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    report = UpstreamPullRequestReport(snapshot)

    assert ThreadIdentifier.RESOLVED not in {
        thread.identifier for thread in report.shown_threads
    }
    assert snapshot.thread(ThreadIdentifier.RESOLVED).comments[0].body not in (
        report.render()
    )


def test_including_resolved_threads_restores_it(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    rendered = UpstreamPullRequestReport(snapshot, include_resolved=True).render()

    assert snapshot.thread(ThreadIdentifier.RESOLVED).comments[0].body in rendered


def test_including_resolved_threads_counts_what_is_shown(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    report = UpstreamPullRequestReport(snapshot, include_resolved=True)

    assert report.heading(len(snapshot.threads)) in report.render()
    assert len(report.shown_threads) == len(snapshot.threads)


# %% pull request resolution


def test_a_branch_resolves_to_the_forks_own_pull_request():
    client = ReplayingClient([RecordedResponse.BRANCH_PULL_REQUESTS.load()])

    number = make_reader(client).resolve_pull_request_number(Example.BRANCH)

    assert number == RECORDED_PULL_REQUEST_NUMBER


def test_the_branch_name_and_upstream_are_sent_as_variables():
    client = ReplayingClient([RecordedResponse.BRANCH_PULL_REQUESTS.load()])

    make_reader(client).resolve_pull_request_number(Example.BRANCH)

    assert client.calls[0].variables == {
        QueryVariable.OWNER: Example.UPSTREAM_OWNER,
        QueryVariable.NAME: Example.UPSTREAM_NAME,
        QueryVariable.HEAD_REF_NAME: Example.BRANCH,
    }


def test_a_branch_of_another_contributor_is_not_claimed():
    client = ReplayingClient(
        [RecordedResponse.BRANCH_PULL_REQUESTS_FOREIGN_OWNER.load()]
    )

    with pytest.raises(UpstreamPullRequestNotFound) as raised:
        make_reader(client).resolve_pull_request_number(Example.BRANCH)

    assert raised.value.branch == Example.BRANCH
    assert raised.value.fork_owner == Example.FORK_OWNER


def test_a_branch_never_promoted_upstream_is_reported_clearly():
    client = ReplayingClient([RecordedResponse.BRANCH_PULL_REQUESTS_NONE.load()])

    with pytest.raises(UpstreamPullRequestNotFound) as raised:
        make_reader(client).resolve_pull_request_number(Example.UNPROMOTED_BRANCH)

    assert raised.value.upstream == UPSTREAM


# %% errors


def declared_errors() -> list[type[UpstreamReadError]]:
    """
    :return: Every error class declared as a dataclass of its own, at any depth below
        :class:`UpstreamReadError`.
    """
    declared, pending = [], [UpstreamReadError]
    while pending:
        error = pending.pop()
        pending.extend(error.__subclasses__())
        if "__dataclass_params__" in vars(error):
            declared.append(error)
    return declared


def test_every_upstream_read_error_is_a_dataclass_exception():
    assert issubclass(UpstreamReadError, DataclassException)


@pytest.mark.parametrize("error", declared_errors(), ids=lambda error: error.__name__)
def test_every_declared_error_implements_its_message_and_correction(error):
    assert not inspect.isabstract(error)


def test_an_error_s_message_carries_its_correction():
    error = UpstreamPullRequestNotFound(
        Example.UNPROMOTED_BRANCH, UPSTREAM, Example.FORK_OWNER
    )

    assert str(error) == (
        f"{error.error_message()}\nSuggestion: {error.suggest_correction()}"
    )


# %% portability


def test_the_configured_upstream_reaches_the_query():
    client = ReplayingClient([RecordedResponse.BRANCH_PULL_REQUESTS.load()])
    elsewhere = Repository("another-organization", "another-repository")
    reader = UpstreamPullRequestReader(client, elsewhere, Example.FOREIGN_OWNER)

    reader.resolve_pull_request_number(Example.BRANCH)

    assert client.calls[0].variables[QueryVariable.OWNER] == elsewhere.owner
    assert client.calls[0].variables[QueryVariable.NAME] == elsewhere.name


def test_the_upstream_is_read_from_the_configuration_file(tmp_path):
    configured = Repository("some-organization", "some-repository")
    configuration = tmp_path / "stack.toml"
    configuration.write_text(
        UPSTREAM_SETTING_TEMPLATE.format(repository=configured), encoding="utf-8"
    )

    assert (
        resolve_upstream_repository(
            CommittedStackConfiguration(configuration, tmp_path)
        )
        == configured
    )


def test_an_explicit_override_outranks_the_configuration_file(tmp_path):
    configured = Repository("some-organization", "some-repository")
    overriding = Repository("override-organization", "override-repository")
    configuration = tmp_path / "stack.toml"
    configuration.write_text(
        UPSTREAM_SETTING_TEMPLATE.format(repository=configured), encoding="utf-8"
    )

    assert (
        resolve_upstream_repository(
            CommittedStackConfiguration(configuration, tmp_path), str(overriding)
        )
        == overriding
    )


def test_a_project_naming_no_upstream_is_a_stated_reason_not_a_crash(
    tmp_path, monkeypatch, caplog
):
    """
    A runner on a project that never named its upstream gets told where to name it.
    """
    monkeypatch.chdir(tmp_path)

    status = main(["--pull-request", "1"])

    assert status == 1
    assert str(ProjectLocation.PROJECT_STACK_CONFIGURATION) in caplog.text


# %% report rendering


@pytest.fixture
def current_state(paginated_client) -> UpstreamPullRequestSnapshot:
    """:return: The snapshot parsed from both recorded pages."""
    return make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )


def test_each_unresolved_thread_is_located_by_file_and_line(current_state):
    rendered = UpstreamPullRequestReport(current_state).render()

    for thread in current_state.unresolved_threads:
        assert thread.location in rendered


def test_comment_bodies_are_reproduced(current_state):
    rendered = UpstreamPullRequestReport(current_state).render()

    for thread in current_state.unresolved_threads:
        for comment in thread.comments:
            assert comment.body in rendered


def test_each_thread_links_back_to_its_first_comment(current_state):
    """
    The report links each unresolved thread to its first comment's page.
    """
    rendered = UpstreamPullRequestReport(current_state).render()

    for thread in current_state.unresolved_threads:
        assert thread.comments[0].page_url in rendered


def test_an_outdated_thread_is_marked_as_such(current_state):
    rendered = UpstreamPullRequestReport(current_state).render()

    assert ThreadMarker.OUTDATED in rendered


def test_the_unresolved_count_is_stated(current_state):
    report = UpstreamPullRequestReport(current_state)

    assert report.heading(len(report.shown_threads)) in report.render()


def test_the_checks_section_states_the_verdict_and_how_many_passed(current_state):
    rendered = UpstreamPullRequestReport(current_state).render()
    checks = current_state.checks
    passed = len(checks.results) - len(checks.unsuccessful)

    assert (
        f"{ReportText.CHECKS_HEADING}: {checks.state} "
        f"({passed}/{len(checks.results)} passed)" in rendered
    )


def test_every_check_that_did_not_pass_is_named_with_its_outcome(current_state):
    rendered = UpstreamPullRequestReport(current_state).render()

    for result in current_state.checks.unsuccessful:
        assert f"**{result.name}** — {result.outcome}" in rendered


def test_a_passing_check_is_not_listed_individually(current_state):
    rendered = UpstreamPullRequestReport(current_state).render()

    [passed] = [result for result in current_state.checks.results if result.succeeded]

    assert f"**{passed.name}**" not in rendered


def test_a_pull_request_without_checks_says_so(current_state):
    """
    A pull request nothing has reported checks for says so.
    """
    unchecked = UpstreamPullRequestSnapshot(
        reference=current_state.reference,
        title=current_state.title,
        reviews=current_state.reviews,
        threads=current_state.threads,
        checks=None,
    )

    rendered = UpstreamPullRequestReport(unchecked).render()

    assert ReportText.NO_CHECKS in rendered


def test_every_review_that_says_something_is_listed_with_its_verdict(current_state):
    rendered = UpstreamPullRequestReport(current_state).render()

    for review in current_state.reviews:
        if review.says_something:
            assert f"- **{review.author.login}** — {review.state}" in rendered


def test_a_verdict_reads_as_words_rather_than_as_github_spells_it(current_state):
    rendered = UpstreamPullRequestReport(current_state).render()

    [requested, *_] = [
        review
        for review in current_state.reviews
        if review.state is ReviewState.CHANGES_REQUESTED
    ]

    assert requested.state in rendered
    assert requested.state.name not in rendered


def test_a_pull_request_with_nothing_outstanding_says_so(current_state):
    """
    A pull request with no unresolved thread says nothing needs acting on.
    """
    settled = UpstreamPullRequestSnapshot(
        reference=current_state.reference,
        title=current_state.title,
        reviews=current_state.reviews,
        threads=[thread for thread in current_state.threads if thread.is_resolved],
        checks=current_state.checks,
    )

    rendered = UpstreamPullRequestReport(settled).render()

    assert ReportText.NO_UNRESOLVED_HEADING in rendered
    assert ReportText.NOTHING_TO_ACT_ON in rendered


# %% gh client


@pytest.fixture
def stubbed_gh(tmp_path, monkeypatch) -> Path:
    """
    Put the ``gh`` stub first on ``PATH``.

    :param tmp_path: pytest's per-test temporary directory.
    :param monkeypatch: The fixture used to prepend the stub directory.
    :return: The directory the stub was installed into.
    """
    stub_directory = tmp_path / "bin"
    stub_directory.mkdir()
    installed = stub_directory / "gh"
    shutil.copy(DatasetLocation.STUBS / "gh.sh", installed)
    installed.chmod(installed.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{stub_directory}{os.pathsep}{os.environ['PATH']}")
    return stub_directory


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_the_data_is_unwrapped(stubbed_gh, monkeypatch):
    """
    The client returns the response's data, not the whole envelope.
    """
    data = {"repository": None}
    monkeypatch.setenv(StubEnvironmentVariable.GRAPHQL_JSON, json.dumps({"data": data}))

    assert GitHubCommandLineClient().execute("query {}", {}) == data


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_the_query_and_variables_are_sent_as_the_request_body(
    stubbed_gh, monkeypatch, tmp_path
):
    """
    The client sends the query and its variables as the request body.
    """
    call_log = tmp_path / "calls.txt"
    monkeypatch.setenv(StubEnvironmentVariable.CALL_LOG, str(call_log))
    monkeypatch.setenv(StubEnvironmentVariable.GRAPHQL_JSON, json.dumps({"data": {}}))
    sent = RecordedCall("query Example {}", {QueryVariable.NUMBER: 513})

    GitHubCommandLineClient().execute(sent.query, sent.variables)

    assert (
        json.loads(call_log.read_text(encoding="utf-8"))
        == GraphQLRequest(sent.query, sent.variables).to_json()
    )


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_failing_gh_invocation_is_raised(stubbed_gh, monkeypatch):
    monkeypatch.setenv(StubEnvironmentVariable.EXIT_CODE, "1")

    with pytest.raises(GitHubCommandFailed) as raised:
        GitHubCommandLineClient().execute("query {}", {})

    assert raised.value.exit_code == 1


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_graphql_errors_are_raised_rather_than_returned(stubbed_gh, monkeypatch):
    """
    Errors GitHub answers with are raised instead of read as data.
    """
    monkeypatch.setenv(
        StubEnvironmentVariable.GRAPHQL_JSON,
        json.dumps({"errors": [{"message": GRAPHQL_ERROR_MESSAGE}]}),
    )

    with pytest.raises(GraphQLErrorsReturned) as raised:
        GitHubCommandLineClient().execute("query {}", {})

    assert raised.value.messages == (GRAPHQL_ERROR_MESSAGE,)


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_job_log_is_asked_for_by_the_job_s_own_endpoint(
    stubbed_gh, monkeypatch, tmp_path
):
    """
    The call carries no flag beside the path: ``gh`` refuses one it does not know,
    such as ``--allow-escape-sequences``, as an unknown flag.
    """
    call_log = tmp_path / "calls.txt"
    monkeypatch.setenv(StubEnvironmentVariable.CALL_LOG, str(call_log))
    monkeypatch.setenv(StubEnvironmentVariable.JOB_LOG, "")

    GitHubCommandLineClient().read_job_log(UPSTREAM, RECORDED_JOB_IDENTIFIER)

    assert call_log.read_text(encoding="utf-8").strip() == (
        f"api {UPSTREAM.job_log_path(RECORDED_JOB_IDENTIFIER)}"
    )


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_job_log_comes_back_as_the_runner_recorded_it(stubbed_gh, monkeypatch):
    recorded = RecordedJobLog.FAILED_JOB_WITHOUT_SUMMARY.load()
    monkeypatch.setenv(StubEnvironmentVariable.JOB_LOG, recorded)

    read = GitHubCommandLineClient().read_job_log(UPSTREAM, RECORDED_JOB_IDENTIFIER)

    assert read == recorded


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_job_log_this_credential_may_not_read_is_none(stubbed_gh, monkeypatch):
    """
    A runner's own token is refused another repository's job logs.
    """
    monkeypatch.setenv(StubEnvironmentVariable.EXIT_CODE, "1")

    read = GitHubCommandLineClient().read_job_log(UPSTREAM, RECORDED_JOB_IDENTIFIER)

    assert read is None


ANNOTATION = {
    "path": "src/module.py",
    "start_line": 12,
    "annotation_level": "failure",
    "message": "AssertionError: 1 != 2",
}
"""
One annotation as the check run annotations endpoint lists it.
"""


def test_an_annotation_reads_its_file_as_a_path_and_its_level_as_a_member():
    annotation = CheckRunAnnotation.from_json(ANNOTATION)

    assert (annotation.path, annotation.annotation_level) == (
        Path(ANNOTATION["path"]),
        AnnotationLevel(ANNOTATION["annotation_level"]),
    )


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_annotations_are_asked_for_by_the_check_run_s_own_endpoint(
    stubbed_gh, monkeypatch, tmp_path
):
    call_log = tmp_path / "calls.txt"
    monkeypatch.setenv(StubEnvironmentVariable.CALL_LOG, str(call_log))
    monkeypatch.setenv(StubEnvironmentVariable.REST_JSON, "[]")

    GitHubCommandLineClient().read_check_annotations(UPSTREAM, RECORDED_JOB_IDENTIFIER)

    assert call_log.read_text(encoding="utf-8").strip() == (
        f"api {UPSTREAM.check_run_annotations_path(RECORDED_JOB_IDENTIFIER)}"
    )


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_annotations_come_back_parsed(stubbed_gh, monkeypatch):
    monkeypatch.setenv(StubEnvironmentVariable.REST_JSON, json.dumps([ANNOTATION]))

    read = GitHubCommandLineClient().read_check_annotations(
        UPSTREAM, RECORDED_JOB_IDENTIFIER
    )

    assert read == [CheckRunAnnotation.from_json(ANNOTATION)]


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_annotations_this_credential_may_not_read_are_none(stubbed_gh, monkeypatch):
    monkeypatch.setenv(StubEnvironmentVariable.EXIT_CODE, "1")

    read = GitHubCommandLineClient().read_check_annotations(
        UPSTREAM, RECORDED_JOB_IDENTIFIER
    )

    assert read is None


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_token_given_to_the_client_is_the_one_gh_runs_with(
    stubbed_gh, monkeypatch, tmp_path
):
    token_log = tmp_path / "tokens.txt"
    monkeypatch.setenv(StubEnvironmentVariable.TOKEN_LOG, str(token_log))
    monkeypatch.setenv(StubEnvironmentVariable.JOB_LOG, "")

    GitHubCommandLineClient(token="a-user-token").read_job_log(
        UPSTREAM, RECORDED_JOB_IDENTIFIER
    )

    assert token_log.read_text(encoding="utf-8").strip() == "a-user-token"


@NEEDS_SCRIPT_AS_EXECUTABLE
def test_a_branch_without_an_upstream_pull_request_exits_without_a_traceback(
    stubbed_gh, monkeypatch, capsys
):
    """
    A search finding no pull request ends with a message, not a traceback.
    """
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setenv(
        StubEnvironmentVariable.GRAPHQL_JSON,
        json.dumps({"data": RecordedResponse.BRANCH_PULL_REQUESTS_NONE.load()}),
    )

    status = main(
        [
            "--branch",
            str(Example.UNPROMOTED_BRANCH),
            "--fork-owner",
            str(Example.FORK_OWNER),
            "--upstream",
            str(UPSTREAM),
            "--source",
            ReadSource.GRAPHQL,
        ]
    )

    assert status == 1
    assert str(Example.UNPROMOTED_BRANCH) in capsys.readouterr().err


# %% the log behind a failed check


def recorded_check(name: RecordedCheck) -> CheckResult:
    """
    Read one recorded check through the model the production code parses into.

    :param name: The check to find.
    :return: The parsed check.
    """
    checks = RecordedResponse.PULL_REQUEST_PAGE_TWO.recorded(
        UPSTREAM
    ).pull_request.checks
    [result] = [result for result in checks.results if result.name == name]
    return result


def test_a_check_link_names_the_job_behind_it():
    failing = recorded_check(RecordedCheck.FAILING)

    assert FailedJob.behind(failing) == FailedJob(
        int(failing.target_url.rsplit("/", maxsplit=1)[-1])
    )


def test_a_link_that_names_no_job_has_no_job_behind_it():
    assert FailedJob.behind(recorded_check(RecordedCheck.LEGACY)) is None


def test_an_excerpt_starts_at_pytest_s_own_summary():
    excerpt = FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB.load()
    )

    assert LogMarker.PYTEST_SUMMARY in excerpt.lines[0]


def test_an_excerpt_keeps_the_line_naming_the_failed_test():
    excerpt = FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB.load()
    )

    assert [line for line in excerpt.lines if line.startswith("FAILED ")]


def test_an_excerpt_drops_the_runner_s_timestamps():
    log = RecordedJobLog.FAILED_JOB.load()
    [recorded] = [line for line in log.splitlines() if LogMarker.PYTEST_SUMMARY in line]

    excerpt = FailureLog.excerpt(str(RecordedCheck.FAILING), log)

    assert excerpt.lines[0] == recorded.split(" ", maxsplit=1)[1]


def test_an_excerpt_stops_where_the_step_failed():
    excerpt = FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB.load()
    )

    assert LogMarker.ERROR_ANNOTATION in excerpt.lines[-1]


def test_an_excerpt_drops_the_colour_a_test_runner_wrote():
    excerpt = FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB.load()
    )

    assert LogFormatting.TERMINAL_ESCAPE.value.search("\n".join(excerpt.lines)) is None


def test_a_job_that_died_before_pytest_is_excerpted_from_its_error_annotations():
    excerpt = FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB_WITHOUT_SUMMARY.load()
    )

    assert all(LogMarker.ERROR_ANNOTATION in line for line in excerpt.lines)


def test_a_log_with_neither_marker_falls_back_to_its_last_lines():
    log = "\n".join(f"line {number}" for number in range(FailureLog.line_limit + 10))

    excerpt = FailureLog.excerpt(str(RecordedCheck.FAILING), log)

    assert excerpt.lines[-1] == f"line {FailureLog.line_limit + 9}"


def test_an_excerpt_is_capped_at_the_line_limit():
    log = "\n".join(f"line {number}" for number in range(FailureLog.line_limit + 10))

    excerpt = FailureLog.excerpt(str(RecordedCheck.FAILING), log)

    assert len(excerpt.lines) == FailureLog.line_limit


def test_an_excerpt_names_the_check_its_job_reported_for():
    excerpt = FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB.load()
    )

    assert excerpt.check_name == RecordedCheck.FAILING


# %% reading the logs a pull request's failures left


def make_failure_log_reader(logs: dict[int, str]) -> FailureLogReader:
    """
    :param logs: The log each job identifier answers with.
    :return: A reader answering from those logs.
    """
    return FailureLogReader(ReplayingJobOutputReader(logs), UPSTREAM)


def failing_job_identifier() -> int:
    """:return: The job the recorded failing check links to."""
    return FailedJob.behind(recorded_check(RecordedCheck.FAILING)).identifier


def test_every_failed_check_with_a_job_behind_it_is_read(current_checks):
    reader = make_failure_log_reader(
        {failing_job_identifier(): RecordedJobLog.FAILED_JOB.load()}
    )

    excerpts = reader.read(current_checks)

    assert [excerpt.check_name for excerpt in excerpts] == [str(RecordedCheck.FAILING)]


def test_a_check_still_running_has_no_log_read_for_it(current_checks):
    reader = make_failure_log_reader(
        {failing_job_identifier(): RecordedJobLog.FAILED_JOB.load()}
    )

    reader.read(current_checks)

    assert [call.job_identifier for call in reader.failed_jobs.calls] == [
        failing_job_identifier()
    ]


def test_a_job_log_is_read_from_the_upstream_repository(current_checks):
    reader = make_failure_log_reader(
        {failing_job_identifier(): RecordedJobLog.FAILED_JOB.load()}
    )

    reader.read(current_checks)

    assert [call.repository for call in reader.failed_jobs.calls] == [UPSTREAM]


def test_a_job_whose_log_is_refused_is_quoted_from_its_annotations(current_checks):
    annotations = [CheckRunAnnotation.from_json(ANNOTATION)]
    reader = FailureLogReader(
        ReplayingJobOutputReader(annotations={failing_job_identifier(): annotations}),
        UPSTREAM,
    )

    (excerpt,) = reader.read(current_checks)

    assert excerpt == FailureLog.from_annotations(
        str(RecordedCheck.FAILING), annotations
    )
    assert excerpt.source is FailureLogSource.CHECK_ANNOTATIONS
    assert excerpt.lines == [annotation.quoted_line for annotation in annotations]


def test_a_job_whose_log_and_annotations_are_refused_says_nothing_was_readable(
    current_checks,
):
    reader = make_failure_log_reader({})

    (excerpt,) = reader.read(current_checks)

    assert excerpt.source is FailureLogSource.NOTHING_READABLE
    assert excerpt.lines == []


def test_a_readable_log_is_quoted_without_reading_annotations(current_checks):
    reader = FailureLogReader(
        ReplayingJobOutputReader(
            logs={failing_job_identifier(): RecordedJobLog.FAILED_JOB.load()},
            annotations={
                failing_job_identifier(): [CheckRunAnnotation.from_json(ANNOTATION)]
            },
        ),
        UPSTREAM,
    )

    (excerpt,) = reader.read(current_checks)

    assert excerpt == FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB.load()
    )


def test_a_commit_with_no_checks_has_no_logs_to_read():
    reader = make_failure_log_reader({})

    assert reader.read(None) == []


# %% quoting the logs in the report


def test_the_report_quotes_each_log_it_was_given(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )
    excerpt = FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB.load()
    )

    rendered = UpstreamPullRequestReport(snapshot, failure_logs=[excerpt]).render()

    assert ReportText.FAILURE_LOGS_HEADING in rendered
    assert excerpt.lines[0] in rendered


@pytest.mark.parametrize(
    "source",
    [FailureLogSource.CHECK_ANNOTATIONS, FailureLogSource.NOTHING_READABLE],
)
def test_the_report_says_where_a_failure_not_read_from_its_log_was_read_from(
    paginated_client, source
):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )
    failure = FailureLog(str(RecordedCheck.FAILING), [], source)

    rendered = UpstreamPullRequestReport(snapshot, failure_logs=[failure]).render()

    assert source.note in rendered


def test_the_report_names_no_source_for_a_failure_read_from_its_log(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )
    excerpt = FailureLog.excerpt(
        str(RecordedCheck.FAILING), RecordedJobLog.FAILED_JOB.load()
    )

    rendered = UpstreamPullRequestReport(snapshot, failure_logs=[excerpt]).render()

    assert all(
        source.note not in rendered
        for source in FailureLogSource
        if source is not FailureLogSource.JOB_LOG
    )


def test_a_report_given_no_logs_leaves_the_section_out(paginated_client):
    snapshot = make_reader(paginated_client).read_current_state(
        RECORDED_PULL_REQUEST_NUMBER
    )

    rendered = UpstreamPullRequestReport(snapshot).render()

    assert ReportText.FAILURE_LOGS_HEADING not in rendered
