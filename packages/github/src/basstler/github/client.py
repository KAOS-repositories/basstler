"""
Reading and writing GitHub through its REST API.

The reading and the writing halves are declared separately, so a caller that must not
write can be handed a reader and provably cannot.
"""

from __future__ import annotations

import itertools
import json
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import timedelta
from enum import StrEnum
from functools import cached_property
from http import HTTPStatus
from http.client import HTTPResponse
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field

from basstler.class_property import classproperty
from basstler.credential_origin import CredentialOrigin
from basstler.environment import GitHubCredentialVariable
from basstler.github.constants import GitHubExecutable
from basstler.github.credential import CredentialProvider, GitHubCredential
from basstler.github.exceptions import (
    GitHubCallFailed,
    GitHubCredentialUnavailableError,
    GitHubRequestFailed,
    GitHubUnreachableError,
)
from basstler.github.repository import GitHubAddress, HasRepository
from basstler.json_model import ValidatedJSONModel
from basstler.text_file import TextFile

# %% the interface


class HttpMethod(StrEnum):
    """
    The HTTP methods the API is called with.
    """

    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"


class GitHubPath(StrEnum):
    """
    The API routes that are not below a repository, ``/``-separated on every platform.
    """

    AUTHENTICATED_USER = "/user"
    """
    The account the request's credential belongs to.
    """


class GitHubReader(ABC):
    """
    Reading REST resources.

    A path is relative to the API root, query included, e.g.
    ``repos/<owner>/<name>/pulls?state=open``.
    """

    @abstractmethod
    def get(self, path: str) -> Any:
        """
        :param path: The resource's path.
        :return: The parsed response.
        """

    @abstractmethod
    def get_pages(self, path: str) -> list[Any]:
        """
        :param path: The listing's path, without a page number.
        :return: Each page's parsed response, first page first.
        """

    def get_entries(self, path: str) -> list[dict[str, Any]]:
        """
        :param path: The path of a listing whose pages are lists.
        :return: Every entry of every page, first page first.
        """
        return [entry for page in self.get_pages(path) for entry in page]


class GitHubAttemptReader(ABC):
    """
    Reading a REST resource that may be refused, such as one that may not exist.
    """

    @abstractmethod
    def attempt_get(self, path: str) -> GitHubResponse:
        """
        Like :meth:`GitHubReader.get`, but a refusal or a call that got no answer is
        returned on the answer instead of raised.
        """


class GitHubWrite(ValidatedJSONModel, ABC):
    """
    A change sent to the REST API, carrying the resource it changes.

    Its body is its fields, except those that only name the resource.
    """

    @classproperty
    @abstractmethod
    def method(cls) -> HttpMethod:
        """
        How the resource is written.
        """

    @property
    @abstractmethod
    def path(self) -> str:
        """
        The resource's path.
        """


class RepositoryWrite(GitHubWrite, HasRepository, ABC):
    """
    A change to a resource of one repository.
    """


class GitHubWriter(ABC):
    """
    Writing REST resources.
    """

    @abstractmethod
    def attempt_send(self, write: GitHubWrite) -> GitHubResponse:
        """
        Like :meth:`send`, but a refusal or a call that got no answer is returned on the
        answer instead of raised.
        """

    def send(self, write: GitHubWrite) -> Any:
        """
        :param write: The change to send.
        :return: The parsed response, ``None`` when it has no body.
        :raises GitHubRequestFailed: If the API refuses the write.
        :raises GitHubUnreachableError: If the write gets no answer.
        """
        return self.attempt_send(write).raise_if_failed()


class GitHubAttemptClient(GitHubAttemptReader, GitHubWriter, ABC):
    """
    Reading and writing REST resources, with a refusal returned on the answer.
    """


class GitHubClient(GitHubReader, GitHubWriter, ABC):
    """
    Reading and writing REST resources.
    """


class GitHubFullClient(GitHubClient, GitHubAttemptClient, ABC):
    """
    Reading and writing REST resources, with a refusal raised or returned on the answer
    as the caller chooses.
    """


# %% the implementation


class PageParameter(StrEnum):
    """
    The query parameter a page of a listing is asked for by.
    """

    PAGE = "page"
    """
    Which page to read, counting from one.
    """


class ResponseHeader(StrEnum):
    """
    The response headers the client reads.
    """

    LINK = "Link"
    """
    The links to the listing's other pages.
    """

    ENTITY_TAG = "ETag"
    """
    The tag of the answered version of the resource.
    """


class RequestHeader(StrEnum):
    """
    The request headers the client sends besides its authorization.
    """

    ACCEPT = "Accept"
    """
    The media type the answer is asked in.
    """

    CONTENT_TYPE = "Content-Type"
    """
    The media type of the body sent.
    """

    IF_NONE_MATCH = "If-None-Match"
    """
    The entity tag of a stored answer, which GitHub answers with 304 while the resource
    is unchanged.
    """


NEXT_PAGE_RELATION = 'rel="next"'
"""
What a ``Link`` header carries when the listing has a page after this one.
"""


class ErrorResponsePassThrough(urllib.request.HTTPErrorProcessor):
    """
    Hands a response with an error status back like any other, so the client decides
    what a refusal means instead of :mod:`urllib` raising.
    """

    def http_response(
        self, request: urllib.request.Request, response: HTTPResponse
    ) -> HTTPResponse:
        return response

    https_response = http_response


SERVER_ERROR_STATUSES = range(HTTPStatus.INTERNAL_SERVER_ERROR, 600)
"""
Every status of the 5xx class, including those past the ones :class:`HTTPStatus` names.
"""


@dataclass(frozen=True)
class RetryPolicy:
    """
    How often, and after how long, a read that GitHub answered with a server error is
    asked again.
    """

    retries: int = 3
    """
    How many times a read is asked again after the first attempt.
    """

    first_delay: timedelta = timedelta(seconds=1)
    """
    The wait before the first retry.
    """

    delay_factor: float = 2.0
    """
    What each wait is multiplied by to give the next one.
    """

    def delays(self) -> list[timedelta]:
        """
        :return: The wait before each retry, first retry first.
        """
        return [
            self.first_delay * self.delay_factor**retry for retry in range(self.retries)
        ]


@dataclass(frozen=True, kw_only=True)
class HasEntityTag:
    """
    Something that carries the entity tag GitHub tags a version of a resource with,
    which a read sends back to be answered 304 while that version is current.
    """

    entity_tag: str | None = None
    """
    The tag of one version of the resource, ``None`` when none is carried.
    """


@dataclass(frozen=True)
class GitHubResponse(HasEntityTag):
    """
    One answer from the API.
    """

    body: Any
    """
    The parsed JSON body, ``None`` when it has none.
    """

    has_next_page: bool = False
    """
    Whether the answer is a page of a listing with a page after it.
    """

    failure: GitHubCallFailed | None = None
    """
    Why the call failed, ``None`` when it succeeded.
    """

    waits: tuple[timedelta, ...] = ()
    """
    The wait before each time the call was asked again, first first.
    """

    unchanged: bool = False
    """
    Whether GitHub answered 304: the resource is unchanged since the entity tag the read
    sent, and the answer carries no body.
    """

    @property
    def is_server_error(self) -> bool:
        """
        :return: Whether GitHub answered with a 5xx status, which asking again may clear.
        """
        return (
            isinstance(self.failure, GitHubRequestFailed)
            and self.failure.status in SERVER_ERROR_STATUSES
        )

    @property
    def is_worth_asking_again(self) -> bool:
        """
        :return: Whether a read may succeed if asked again: GitHub answered with a
            server error, or the call got no answer, as when the connection dropped.
        """
        return self.is_server_error or isinstance(self.failure, GitHubUnreachableError)

    @property
    def is_not_found(self) -> bool:
        """
        :return: Whether GitHub answered 404: no such resource, or none this credential
            may see.
        """
        return (
            isinstance(self.failure, GitHubRequestFailed)
            and self.failure.status == HTTPStatus.NOT_FOUND
        )

    def raise_if_failed(self) -> Any:
        """
        :return: :attr:`body`.
        :raises GitHubCallFailed: If the call did not succeed.
        """
        if self.failure is not None:
            raise self.failure
        return self.body


# %% answers kept between runs


class StoredResponse(HasEntityTag, ValidatedJSONModel):
    """
    A successful answer to a read, kept with the entity tag GitHub tagged it with.
    """

    body: dict[str, Any] | list[Any]
    """
    The parsed JSON body: an object, or a page of a listing.
    """

    has_next_page: bool
    """
    Whether the answer is a page of a listing with a page after it.
    """


class ResponseStore(ValidatedJSONModel):
    """
    The tagged answers to earlier reads, by path, so a read of an unchanged resource is
    answered by GitHub with 304, which does not count against the rate limit.
    """

    responses: dict[str, StoredResponse] = field(default_factory=dict)
    """
    The latest tagged answer to each path read.
    """

    unchanged_reads: Annotated[list[str], Field(exclude=True)] = field(
        default_factory=list
    )
    """
    The path of each read GitHub answered as unchanged since this store was read in,
    which a written store leaves out.
    """

    @classmethod
    def from_file(cls, file: Path) -> ResponseStore:
        """
        :param file: Where :meth:`write_to` wrote a store.
        :return: The store written there, an empty one when there is no such file.
        """
        if not file.exists():
            return cls()
        return cls.from_json(json.loads(TextFile(file).read()))

    def write_to(self, file: Path) -> None:
        """
        :param file: Where to write the store, replacing what is there.
        """
        TextFile(file).write(json.dumps(self.to_json()))

    def conditional_headers(self, path: str) -> dict[str, str]:
        """
        :param path: The path about to be read.
        :return: The header asking GitHub to answer 304 while the stored answer is
            current, none when no answer is stored.
        """
        stored = self.responses.get(path)
        if stored is None or stored.entity_tag is None:
            return {}
        return {RequestHeader.IF_NONE_MATCH: stored.entity_tag}

    def answer(self, path: str, response: GitHubResponse) -> GitHubResponse:
        """
        Keep a tagged answer, and answer an unchanged read from the store.

        :param path: The path read.
        :param response: What GitHub answered.
        :return: The stored answer when GitHub answered that it is unchanged, else
            *response*.
        """
        stored = self.responses.get(path)
        if response.unchanged and stored is not None:
            self.unchanged_reads.append(path)
            return GitHubResponse(
                stored.body, stored.has_next_page, waits=response.waits
            )
        if response.failure is None and response.entity_tag is not None:
            self.responses[path] = StoredResponse(
                entity_tag=response.entity_tag,
                body=response.body,
                has_next_page=response.has_next_page,
            )
        return response


@dataclass(frozen=True, kw_only=True)
class GitHubHttpClient(GitHubFullClient, ABC):
    """
    HTTPS requests through the environment's proxy, authenticated as a subclass says.

    A listing is read page by page with the ``page`` parameter on the path it was asked
    for. The URL a ``Link`` header names is never followed: GitHub writes it as a
    ``repositories/<id>/`` path, which the cloud session proxy refuses.
    """

    api_root: str = GitHubAddress.API
    """
    The URL every path is relative to.
    """

    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    """
    When a read answered with a server error is asked again.

    A write is never sent again, since GitHub may have applied it.
    """

    response_store: ResponseStore | None = None
    """
    Where tagged answers are kept, so each read of a stored path is conditional;
    ``None`` reads every resource in full.
    """

    @property
    @abstractmethod
    def authorization_headers(self) -> dict[str, str]:
        """
        The headers every request authenticates with, none for an unauthenticated one.

        :raises GitHubCredentialUnavailableError: If the client needs a token and has
            none.
        """

    @property
    @abstractmethod
    def credential_origin(self) -> CredentialOrigin:
        """
        Where the token the requests authenticate with comes from.
        """

    def get(self, path: str) -> Any:
        return self.attempt_get(path).raise_if_failed()

    def attempt_get(self, path: str) -> GitHubResponse:
        return self._read(path)

    def get_pages(self, path: str) -> list[Any]:
        pages: list[Any] = []
        for page_number in itertools.count(1):
            response = self._read(self._page_path(path, page_number))
            pages.append(response.raise_if_failed())
            if not response.has_next_page:
                break
        return pages

    def attempt_send(self, write: GitHubWrite) -> GitHubResponse:
        return self._exchange(write.method, write.path, write.to_json(), {})

    @staticmethod
    def _page_path(path: str, page_number: int) -> str:
        """
        :param path: A listing's path.
        :param page_number: The page to ask for, counting from one.
        :return: The path asking for that page.
        """
        parts = urllib.parse.urlsplit(path)
        query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        query.append((PageParameter.PAGE, str(page_number)))
        return urllib.parse.urlunsplit(
            parts._replace(query=urllib.parse.urlencode(query, safe=":"))
        )

    def _read(self, path: str) -> GitHubResponse:
        """
        Read a resource, asking again as :attr:`retry_policy` says while the answer
        :attr:`GitHubResponse.is_worth_asking_again`.

        :param path: The path below :attr:`api_root`.
        :return: The last answer, with the waits made before it; the stored answer
            when GitHub answered that it is unchanged.
        """
        conditional_headers = (
            {}
            if self.response_store is None
            else self.response_store.conditional_headers(path)
        )
        response = self._exchange(HttpMethod.GET, path, None, conditional_headers)
        waits: list[timedelta] = []
        for delay in self.retry_policy.delays():
            if not response.is_worth_asking_again:
                break
            time.sleep(delay.total_seconds())
            waits.append(delay)
            response = self._exchange(HttpMethod.GET, path, None, conditional_headers)
        response = replace(response, waits=tuple(waits))
        if self.response_store is None:
            return response
        return self.response_store.answer(path, response)

    def _exchange(
        self,
        method: HttpMethod,
        path: str,
        payload: Mapping[str, Any] | None,
        conditional_headers: Mapping[str, str],
    ) -> GitHubResponse:
        """
        Make one call, authenticated as :attr:`authorization_headers` says.

        :param method: The HTTP method.
        :param path: The path below :attr:`api_root`.
        :param payload: The JSON body, ``None`` for a read.
        :param conditional_headers: The headers making a read conditional, none for an
            unconditional call.
        :return: The answer, carrying the failure when the API answers with an error
            status or does not answer.
        :raises GitHubCredentialUnavailableError: If the client needs a token and has
            none.
        """
        request = urllib.request.Request(
            f"{self.api_root}/{path.removeprefix('/')}",
            method=method,
            data=None if payload is None else json.dumps(payload).encode(),
            headers={
                **self.authorization_headers,
                **conditional_headers,
                RequestHeader.ACCEPT: "application/vnd.github+json",
                RequestHeader.CONTENT_TYPE: "application/json",
            },
        )
        opener = urllib.request.build_opener(ErrorResponsePassThrough)
        try:
            with opener.open(request) as response:
                status = response.status
                raw_body = response.read()
                links = response.headers.get(ResponseHeader.LINK) or ""
                entity_tag = response.headers.get(ResponseHeader.ENTITY_TAG)
        except OSError as error:
            return GitHubResponse(
                None, failure=GitHubUnreachableError(method, path, str(error))
            )
        if status == HTTPStatus.NOT_MODIFIED:
            return GitHubResponse(None, unchanged=True)
        if status >= HTTPStatus.MULTIPLE_CHOICES:
            return GitHubResponse(
                None,
                failure=GitHubRequestFailed.for_status(
                    status=status,
                    detail=raw_body.decode(errors="replace"),
                    method=method,
                    path=path,
                    credential_origin=self.credential_origin,
                ),
            )
        return GitHubResponse(
            json.loads(raw_body) if raw_body else None,
            NEXT_PAGE_RELATION in links,
            entity_tag=entity_tag,
        )


@dataclass(frozen=True)
class GitHubRestClient(GitHubHttpClient):
    """
    Requests authenticated with a token.
    """

    token: str | None = None
    """
    The credential the requests authenticate with; ``None`` reads it, at the first
    request, from the first token variable set, else from ``gh``'s login.
    """

    @cached_property
    def found_credential(self) -> GitHubCredential | None:
        """
        :return: The token the requests authenticate with, and where it came from;
            ``None`` if no token was given and neither the environment nor ``gh`` has
            one.
        """
        if self.token:
            return GitHubCredential(self.token, CredentialProvider.CALLER)
        variable = GitHubCredentialVariable.first_set()
        if variable is not None:
            return GitHubCredential(variable.read(), variable)
        executable = shutil.which(GitHubExecutable.COMMAND_LINE)
        if executable is None:
            return None
        login = subprocess.run(
            [executable, "auth", "token"], capture_output=True, encoding="utf-8"
        )
        if login.returncode != 0 or not login.stdout.strip():
            return None
        return GitHubCredential(login.stdout.strip(), CredentialProvider.GH_LOGIN)

    @property
    def credential(self) -> GitHubCredential:
        """
        :return: The token the requests authenticate with, and where it came from.
        :raises GitHubCredentialUnavailableError: If no token was given and neither the
            environment nor ``gh`` has one.
        """
        if self.found_credential is None:
            raise GitHubCredentialUnavailableError(tuple(GitHubCredentialVariable))
        return self.found_credential

    @property
    def authorization_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.credential.token}"}

    @property
    def credential_origin(self) -> CredentialOrigin:
        return self.credential.origin


@dataclass(frozen=True)
class UnauthenticatedGitHubRestClient(GitHubHttpClient):
    """
    Requests that send no token, for the endpoints GitHub answers without one.
    """

    @property
    def authorization_headers(self) -> dict[str, str]:
        return {}

    @property
    def credential_origin(self) -> CredentialOrigin:
        return CredentialProvider.NO_TOKEN
