"""
Serving the locally built plan site on the loopback address.
"""

from __future__ import annotations

import json
import socket
from dataclasses import dataclass, field
from enum import StrEnum
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import override
from urllib.parse import parse_qsl, urlencode, urlsplit

from basstler.class_property import classproperty
from basstler.github.client import (
    GitHubAttemptReader,
    GitHubRestClient,
    PageParameter,
)
from basstler.github.exceptions import GitHubRequestFailed
from basstler.github.repository import Repository
from basstler.github.repository_access import ListingParameter
from basstler.plan_site.__main__ import SiteFile
from basstler.plan_site.local_site import LocalBuildAttribute, LocalSite
from basstler.plan_site.locations import SiteTemplate
from basstler.plan_site.release_notice import ReleaseNotice
from basstler.render_common import TemplatePage
from basstler.text_file import TextFile

# %% the server


class PageMarkup(StrEnum):
    """
    The markup of a built page the server looks for.
    """

    BODY_START = "<body>"
    """
    Where a page's body starts.
    """


@dataclass(frozen=True)
class BuiltPage:
    """
    A page of the build, as the server sends it.
    """

    markup: str
    """
    The page's HTML.
    """

    def with_build_status(self, build_status: str) -> str:
        """
        :param build_status: The markup saying how current the build is.
        :return: The page with *build_status* first in its body, so it covers nothing.
        """
        opening, body_start, content = self.markup.partition(PageMarkup.BODY_START)
        if not body_start:
            return f"{build_status}{self.markup}"
        return f"{opening}{body_start}{build_status}{content}"


@dataclass(eq=False)
class LocalSiteServer(ThreadingHTTPServer):
    """
    Serves a :class:`LocalSite`, refusing requests naming any other host.
    """

    site: LocalSite
    """
    The site to serve.
    """

    port: int
    """
    The port asked for, any free one when 0; :attr:`server_port` is the one it listens
    on.
    """

    github: GitHubAttemptReader = field(default_factory=GitHubRestClient)
    """
    What reads pull requests for the pages, as the viewer ``gh`` is logged in as.
    """

    release_notice: ReleaseNotice | None = None
    """
    What tells the pages of a newer release, ``None`` to tell them nothing.
    """

    def __post_init__(self) -> None:
        super().__init__((self.loopback_address, self.port), LocalSiteRequestHandler)

    @classproperty
    def loopback_address(cls) -> str:
        """
        The only address the site is served on, so no other computer reaches it.
        """
        return "127.0.0.1"

    @classproperty
    def github_api_path(cls) -> str:
        """
        The path under which the server answers the pages' reads of GitHub's API.
        """
        return "github-api"

    @classmethod
    def api_root_under(cls, site_url: str) -> str:
        """
        :param site_url: The address the site is served from.
        :return: Where its pages read GitHub's API, through this server.
        """
        return f"{site_url.rstrip('/')}/{cls.github_api_path}"

    @classmethod
    def url_on_port(cls, port: int) -> str:
        """
        :param port: The port the site is served from.
        :return: The address the site is served from.
        """
        return f"http://{cls.loopback_address}:{port}/"

    @classmethod
    def port_is_taken(cls, port: int) -> bool:
        """
        :return: Whether a server already listens on *port* of the loopback address.
        """
        with socket.socket() as probe:
            return probe.connect_ex((cls.loopback_address, port)) == 0

    @property
    def url(self) -> str:
        """
        The address the site is served from.
        """
        return self.url_on_port(self.server_port)

    @property
    def hosts(self) -> frozenset[str]:
        """
        The ``Host`` headers a request on this computer names the server with.
        """
        return frozenset(
            f"{host}:{self.server_port}"
            for host in (self.loopback_address, "localhost")
        )


# %% reading GitHub for a page


@dataclass(frozen=True)
class PagePullRequestRead:
    """
    A page's read of a pull request or a repository's pull requests: the only reads of
    GitHub the server makes for a page, so no page reads anything else with the login.
    """

    path: str
    """
    The REST path read, relative to GitHub's API.
    """

    @classproperty
    def listing_parameters(cls) -> frozenset[str]:
        """
        The query parameters a listing is read with; any other is dropped.
        """
        return frozenset(
            (ListingParameter.STATE, ListingParameter.PAGE_SIZE, PageParameter.PAGE)
        )

    @classmethod
    def from_request(cls, request_path: str) -> PagePullRequestRead | None:
        """
        :param request_path: The path a page asked the server for, under
            :attr:`LocalSiteServer.github_api_path`.
        :return: The read it asks for, ``None`` when it is no pull request read.
        """
        address = urlsplit(request_path)
        path = address.path.removeprefix(f"/{LocalSiteServer.github_api_path}/")
        words = path.split("/")
        if len(words) < 3 or not Repository.is_full_name(f"{words[1]}/{words[2]}"):
            return None
        repository = Repository.parse(f"{words[1]}/{words[2]}")
        if path == repository.pull_requests_path:
            kept = [
                (key, value)
                for key, value in parse_qsl(address.query)
                if key in cls.listing_parameters
            ]
            return cls(f"{path}?{urlencode(kept)}")
        number = words[-1]
        if number.isdigit() and path == repository.pull_request_path(int(number)):
            return cls(path)
        return None


# %% answering a request


@dataclass(eq=False)
class LocalSiteRequestHandler(SimpleHTTPRequestHandler):
    """
    Answers a page view with a current build, and a form post by building anew.
    """

    request: socket.socket
    """
    The connection the request came on.
    """

    client_address: tuple[str, int]
    """
    The address it came from.
    """

    server: LocalSiteServer
    """
    The server this request came to, holding the site it serves.
    """

    def __post_init__(self) -> None:
        # Files are served only from the current build, which each request names.
        super().__init__(self.request, self.client_address, self.server, directory=None)

    @override
    def parse_request(self) -> bool:
        """
        Refuse, as :meth:`SimpleHTTPRequestHandler.parse_request` does not, a ``Host``
        naming another server.
        """
        if not super().parse_request():
            return False
        # A page of another site resolving its name to this computer must not read ours.
        if self.headers.get("Host") not in self.server.hosts:
            self.send_error(HTTPStatus.MISDIRECTED_REQUEST)
            return False
        return True

    @override
    def end_headers(self) -> None:
        """
        Forbid caching, so a page is never older than the build.
        """
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    @override
    def do_GET(self) -> None:
        """
        Rebuild a stale site before serving a page, and add the build's status to it.
        """
        path = urlsplit(self.path).path
        if path.startswith(f"/{LocalSiteServer.github_api_path}/"):
            self.send_github_read(PagePullRequestRead.from_request(self.path))
            return
        is_page = path.endswith(("/", f"/{SiteFile.PAGE}"))
        if is_page:
            self.server.site.refresh_if_stale()
        if self.server.site.current is None:
            self.send_page(HTTPStatus.SERVICE_UNAVAILABLE, "")
            return
        self.directory = str(self.server.site.current)
        file = Path(self.translate_path(self.path))
        if is_page and path.endswith("/"):
            file /= SiteFile.PAGE
        if is_page and file.is_file():
            self.send_page(HTTPStatus.OK, TextFile(file).read())
            return
        super().do_GET()

    @override
    def do_HEAD(self) -> None:
        """
        Describe a file of the current build, never one outside it.
        """
        if self.server.site.current is None:
            self.send_error(HTTPStatus.SERVICE_UNAVAILABLE)
            return
        self.directory = str(self.server.site.current)
        super().do_HEAD()

    def do_POST(self) -> None:
        """
        Start building the site anew, and send the browser back to the page it posted
        from without waiting for the build.
        """
        origin = self.headers.get("Origin")
        if origin is not None and urlsplit(origin).netloc not in self.server.hosts:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        self.server.site.refresh_in_background()
        self.send_response(HTTPStatus.SEE_OTHER)
        # One leading slash only: two would send the browser to another host.
        self.send_header("Location", f"/{self.path.lstrip('/')}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    @override
    def list_directory(self, path: str) -> None:
        """
        Refuse to list a directory, unlike
        :meth:`SimpleHTTPRequestHandler.list_directory`.
        """
        self.send_error(HTTPStatus.NOT_FOUND)

    def send_github_read(self, read: PagePullRequestRead | None) -> None:
        """
        Answer a page's read of GitHub with what GitHub answers the server.

        :param read: The read, ``None`` when the page asked for anything else.
        """
        if read is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        response = self.server.github.attempt_get(read.path)
        if isinstance(response.failure, GitHubRequestFailed):
            self.send_error(response.failure.status)
            return
        if response.failure is not None:
            self.send_error(HTTPStatus.BAD_GATEWAY)
            return
        encoded = json.dumps(response.body).encode()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def send_page(self, status: HTTPStatus, page: str) -> None:
        """
        :param status: The answer's status.
        :param page: The built page, which the build's status is added to.
        """
        site = self.server.site
        build_status = TemplatePage.render_named_template(
            SiteTemplate.LOCAL_BUILD_STATUS.name,
            built_at=(
                site.built_at.astimezone().strftime("%Y-%m-%d %H:%M:%S")
                if site.built_at is not None
                else None
            ),
            failure=site.failure,
            rebuilding=site.rebuilding,
            release_notice=self.server.release_notice,
            local_build_attribute=LocalBuildAttribute,
        )
        encoded = BuiltPage(page).with_build_status(build_status).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)
