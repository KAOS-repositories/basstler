"""
Tests for serving the local plan site on the loopback address.
"""

from __future__ import annotations

import http.client
import json
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from urllib.parse import urlencode

import pytest

from basstler.environment import GitHubCredentialVariable
from basstler.github.client import (
    GitHubAttemptReader,
    GitHubResponse,
    HttpMethod,
    PageParameter,
)
from basstler.github.exceptions import GitHubRequestFailed
from basstler.github.repository import PullRequestReference, Repository
from basstler.github.repository_access import ListingParameter, PullRequestListState
from basstler.plan_site.local_server import BuiltPage, LocalSiteServer
from basstler.github.release_version import ReleaseVersion
from basstler.plan_site.local_site import LocalSite
from basstler.plan_site.release_notice import ReleaseNotice
from basstler.text_file import TextFile

from .test_local_site import HeldRebuilds, NumberedBuild, SettableClock, run_at_once
from .test_release_notice import FixedReleases

# %% the server


@pytest.fixture
def numbered_build() -> NumberedBuild:
    """
    A build that succeeds and numbers its pages.
    """
    return NumberedBuild()


@pytest.fixture
def server(numbered_build: NumberedBuild, tmp_path: Path) -> Iterator[LocalSiteServer]:
    """
    :return: A server on a free port, answering on a thread of its own.
    """
    server = LocalSiteServer(
        LocalSite(
            numbered_build,
            tmp_path,
            clock=SettableClock(),
            start_rebuild=run_at_once,
        ),
        port=0,
    )
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


def request(
    server: LocalSiteServer,
    method: str = "GET",
    path: str = "/",
    headers: dict[str, str] | None = None,
) -> tuple[HTTPStatus, str, http.client.HTTPMessage]:
    """
    :return: The status, body and headers of one request to *server*.
    """
    connection = http.client.HTTPConnection(*server.server_address)
    connection.request(method, path, headers=headers or {})
    response = connection.getresponse()
    body = response.read().decode()
    connection.close()
    return HTTPStatus(response.status), body, response.headers


def test_the_server_listens_on_the_loopback_address_only(server: LocalSiteServer):
    """
    The server binds 127.0.0.1, so no other computer reaches it.
    """
    assert server.server_address[0] == "127.0.0.1"


def test_a_page_view_serves_the_built_page_with_a_refresh_button(
    server: LocalSiteServer,
):
    """
    A page is served from the build with the local site's Refresh button added.
    """
    status, body, _ = request(server)

    assert status == HTTPStatus.OK
    assert "build 1" in body
    assert '<button type="submit">Refresh</button>' in body


def test_refreshing_rebuilds_and_returns_to_the_page(server: LocalSiteServer):
    """
    Posting the Refresh form builds anew and redirects back to the page.
    """
    request(server)

    status, _, headers = request(server, "POST", "/")

    assert (status, headers["Location"]) == (HTTPStatus.SEE_OTHER, "/")
    assert "build 2" in request(server)[1]


def test_a_refresh_answers_at_once_and_the_page_says_it_is_rebuilding(
    server: LocalSiteServer,
):
    """
    Refresh returns before the rebuild finishes; until then the page serves the last
    build and says a newer one is on its way.
    """
    request(server)
    server.site.start_rebuild = HeldRebuilds()

    status, _, _ = request(server, "POST", "/")
    _, body, _ = request(server)

    assert status == HTTPStatus.SEE_OTHER
    assert "build 1" in body
    assert "Rebuilding" in body


def test_a_refresh_never_redirects_off_the_site(server: LocalSiteServer):
    """
    A path that would read as another host still redirects within the site.
    """
    _, _, headers = request(server, "POST", "//elsewhere.example/")

    assert headers["Location"] == "/elsewhere.example/"


def test_a_failed_build_is_shown_on_the_page(
    server: LocalSiteServer, numbered_build: NumberedBuild
):
    """
    A failed rebuild keeps the last build and shows the failure, escaped.
    """
    request(server)
    numbered_build.failure = "<GitHub> is unreachable"

    request(server, "POST", "/")
    _, body, _ = request(server)

    assert "build 1" in body
    assert "&lt;GitHub&gt; is unreachable" in body


def test_with_no_build_yet_the_failure_is_served(
    server: LocalSiteServer, numbered_build: NumberedBuild
):
    """
    Before any build succeeds, the failure is served as unavailable.
    """
    numbered_build.failure = "no credential"

    status, body, _ = request(server)

    assert status == HTTPStatus.SERVICE_UNAVAILABLE
    assert "no credential" in body


def test_a_request_naming_another_host_is_refused(
    server: LocalSiteServer, numbered_build: NumberedBuild
):
    """
    A request whose ``Host`` is not this server is refused before it builds anything.
    """
    status, _, _ = request(server, headers={"Host": "elsewhere.example"})

    assert (status, numbered_build.runs) == (HTTPStatus.MISDIRECTED_REQUEST, 0)


def test_a_refresh_from_another_origin_is_refused(
    server: LocalSiteServer, numbered_build: NumberedBuild
):
    """
    A Refresh posted by another site's page is refused before it builds anything.
    """
    status, _, _ = request(
        server, "POST", "/", headers={"Origin": "http://elsewhere.example"}
    )

    assert (status, numbered_build.runs) == (HTTPStatus.FORBIDDEN, 0)


def test_a_missing_page_is_not_found_and_no_directory_is_listed(
    server: LocalSiteServer,
):
    """
    A path the build has no page for is not found, never a directory listing.
    """
    request(server)

    assert request(server, path="/missing/")[0] == HTTPStatus.NOT_FOUND


def test_a_head_request_reads_the_build_never_the_working_directory(
    server: LocalSiteServer,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    Asking only for a file's headers answers from the build as a page view does, so no
    file outside it is described.
    """
    outside = tmp_path_factory.mktemp("outside")
    TextFile(outside / "secret.txt").write("not the site's")
    monkeypatch.chdir(outside)
    request(server)

    statuses = (request(server, "HEAD", "/secret.txt")[0], request(server, "HEAD")[0])

    assert statuses == (HTTPStatus.NOT_FOUND, HTTPStatus.OK)


# %% reading GitHub for the pages


@dataclass
class RecordedGitHub(GitHubAttemptReader):
    """
    Answers every read with :attr:`answer`, keeping each path read.
    """

    answer: GitHubResponse = field(
        default_factory=lambda: GitHubResponse({"number": 7, "state": "open"})
    )
    """
    What every read is answered with.
    """

    paths: list[str] = field(default_factory=list)
    """
    Every path read, first first.
    """

    def attempt_get(self, path: str) -> GitHubResponse:
        self.paths.append(path)
        return self.answer


@pytest.fixture
def github() -> RecordedGitHub:
    """
    GitHub, answering every read with one open pull request.
    """
    return RecordedGitHub()


@pytest.fixture
def reading_server(
    numbered_build: NumberedBuild, github: RecordedGitHub, tmp_path: Path
) -> Iterator[LocalSiteServer]:
    """
    :return: A server reading GitHub through :func:`github`, on a free port.
    """
    server = LocalSiteServer(
        LocalSite(
            numbered_build, tmp_path, clock=SettableClock(), start_rebuild=run_at_once
        ),
        port=0,
        github=github,
    )
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


def test_a_pull_request_is_read_from_github_for_the_page(
    reading_server: LocalSiteServer, github: RecordedGitHub
):
    """
    A page's read of one pull request is answered with what GitHub answers the server,
    so a private repository's state is as current as a public one's.
    """
    pull_request = PullRequestReference(Repository("owner", "private"), 7)
    path = f"/{LocalSiteServer.github_api_path}/{pull_request.repository.pull_request_path(7)}"

    status, body, _ = request(reading_server, path=path)

    assert (status, json.loads(body)) == (HTTPStatus.OK, github.answer.body)
    assert github.paths == [pull_request.repository.pull_request_path(7)]


def test_a_listing_is_read_with_only_the_listing_parameters(
    reading_server: LocalSiteServer, github: RecordedGitHub
):
    """
    A page's read of a repository's pull requests passes on only which state, how many
    and which page; any other parameter is dropped.
    """
    repository = Repository("owner", "private")
    query = urlencode(
        {
            ListingParameter.STATE: PullRequestListState.ALL.state_parameter_value,
            ListingParameter.PAGE_SIZE: 100,
            PageParameter.PAGE: 2,
        }
    )
    path = (
        f"/{LocalSiteServer.github_api_path}/{repository.pull_requests_path}"
        f"?{query}&access_token=stolen"
    )

    request(reading_server, path=path)

    assert github.paths == [f"{repository.pull_requests_path}?{query}"]


def test_a_read_of_anything_but_pull_requests_is_refused(
    reading_server: LocalSiteServer, github: RecordedGitHub
):
    """
    The server reads GitHub only for pull requests, so no page can read the user's other
    data with their login.
    """
    status, _, _ = request(
        reading_server, path=f"/{LocalSiteServer.github_api_path}/user"
    )

    assert (status, github.paths) == (HTTPStatus.NOT_FOUND, [])


def test_a_read_github_refuses_is_refused_the_same_way(
    reading_server: LocalSiteServer, github: RecordedGitHub
):
    """
    A pull request GitHub will not show is answered with GitHub's own status.
    """
    github.answer = GitHubResponse(
        None,
        failure=GitHubRequestFailed.for_status(
            HTTPStatus.NOT_FOUND,
            "Not Found",
            HttpMethod.GET,
            "repos/owner/private/pulls/7",
            GitHubCredentialVariable.GH_TOKEN,
        ),
    )
    path = (
        f"/{LocalSiteServer.github_api_path}/"
        f"{Repository('owner', 'private').pull_request_path(7)}"
    )

    assert request(reading_server, path=path)[0] == HTTPStatus.NOT_FOUND


# %% a newer release


def test_a_page_names_a_newer_release_than_the_one_serving_it(
    numbered_build: NumberedBuild, tmp_path: Path
):
    """
    A viewer learns from the page itself that the site runs an older release.
    """
    notice = ReleaseNotice(
        ReleaseVersion(4, 7, 0), FixedReleases(None, "", ReleaseVersion(4, 8, 0))
    )
    notice.check()
    server = LocalSiteServer(
        LocalSite(
            numbered_build, tmp_path, clock=SettableClock(), start_rebuild=run_at_once
        ),
        port=0,
        release_notice=notice,
    )
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    _, body, _ = request(server)

    server.shutdown()
    thread.join()
    server.server_close()
    assert f"basstler {notice.newer_release} is out" in body
    assert f"this site runs {notice.served_release}" in body


# %% where the build's status goes


def test_the_build_status_opens_the_page_body_so_it_covers_nothing():
    """
    The status is the first thing in the page's body, above the content and in its flow.
    """
    page = BuiltPage("<html><body><main>plans</main></body></html>")

    assert page.with_build_status("<form>status</form>") == (
        "<html><body><form>status</form><main>plans</main></body></html>"
    )


def test_the_build_status_opens_a_page_without_a_body_tag():
    """
    A page without a body tag starts with the status.
    """
    assert BuiltPage("plans").with_build_status("<form>status</form>") == (
        "<form>status</form>plans"
    )
