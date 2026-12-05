"""
The interfaces through which GitHub is read, and the client implementing them through
``gh``.
"""

from __future__ import annotations

import json
import os
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from basstler.class_property import classproperty
from basstler.github.constants import GitHubExecutable
from basstler.github.graphql import GraphQLRequest, GraphQLResponse
from basstler.environment import GitHubCredentialVariable
from basstler.github.repository import Repository
from basstler.github.rest_models import CheckRunAnnotation
from basstler.upstream_reviews.exceptions import (
    GitHubCommandFailed,
)

# %% client


class FailedJobReader(ABC):
    """
    Reads what one Actions job left behind: its log, and the lines its check run
    flagged.
    """

    @abstractmethod
    def read_job_log(self, repository: Repository, job_identifier: int) -> str | None:
        """
        Read one job's whole log.

        :param repository: The repository the job ran in.
        :param job_identifier: The job to read.
        :return: The log, exactly as the runner recorded it, ``None`` when this
            credential may not read it.
        """

    @abstractmethod
    def read_check_annotations(
        self, repository: Repository, job_identifier: int
    ) -> list[CheckRunAnnotation] | None:
        """
        Read the lines a job's check run flagged.

        :param repository: The repository the job ran in.
        :param job_identifier: The job, whose number is its check run's.
        :return: The annotations, ``None`` when this credential may not read them.
        """


class GraphQLClient(ABC):
    """
    Sends a GraphQL document to GitHub and returns its ``data`` data.
    """

    @abstractmethod
    def execute(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        """
        Run one GraphQL query.

        :param query: The GraphQL document.
        :param variables: The document's variables.
        :return: The response's ``data`` data.
        """


@dataclass
class GitHubCommandLineClient(GraphQLClient, FailedJobReader):
    """
    A client that shells out to ``gh api`` for GraphQL and what failed jobs left.

    .. note:: A runner's own token reads only its own repository's job logs, so another
        repository's log is refused, even where that repository is public.

    A runner ships ``gh`` and authenticates it from ``GITHUB_TOKEN``, and a Claude Code
    session's proxy authenticates it for the repositories the session has attached, so
    this holds no credential handling of its own.
    """

    executable: str = GitHubExecutable.COMMAND_LINE
    """
    The command to invoke, overridable for testing.
    """

    token: str | None = None
    """
    The token ``gh`` authenticates with, ``None`` for the one it finds itself.
    """

    @classproperty
    def allow_escape_sequences(cls) -> str:
        """
        What ``gh`` wants before it will print a log at all: a test runner colours its
        own output, and ``gh`` refuses to write terminal escape sequences it was not
        asked for.
        """
        return "--allow-escape-sequences"

    def execute(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        """
        Run one GraphQL query through ``gh``.

        :param query: The GraphQL document.
        :param variables: The document's variables.
        :return: The response's ``data`` data.
        :raises GitHubCommandFailed: If ``gh`` exits non-zero.
        :raises GraphQLErrorsReturned: If GitHub answers with errors.
        """
        request = json.dumps(GraphQLRequest(query, variables).to_json())
        return GraphQLResponse.from_json(
            json.loads(self._run(["api", "graphql", "--input", "-"], request))
        ).result()

    def read_job_log(self, repository: Repository, job_identifier: int) -> str | None:
        completed = self._attempt(
            [
                "api",
                self.allow_escape_sequences,
                repository.job_log_path(job_identifier),
            ]
        )
        return completed.stdout if completed.returncode == 0 else None

    def read_check_annotations(
        self, repository: Repository, job_identifier: int
    ) -> list[CheckRunAnnotation] | None:
        completed = self._attempt(
            ["api", repository.check_run_annotations_path(job_identifier)]
        )
        if completed.returncode != 0:
            return None
        return [
            CheckRunAnnotation.from_json(entry)
            for entry in json.loads(completed.stdout)
        ]

    def _run(self, arguments: list[str], standard_input: str | None = None) -> str:
        """
        Invoke ``gh`` once and hand back what it wrote.

        :param arguments: The arguments to pass.
        :param standard_input: What to write to its standard input, if anything.
        :return: Its standard output.
        :raises GitHubCommandFailed: If it exits non-zero.
        """
        completed = self._attempt(arguments, standard_input)
        if completed.returncode != 0:
            raise GitHubCommandFailed(
                self.executable, completed.returncode, completed.stderr.strip()
            )
        return completed.stdout

    def _attempt(
        self, arguments: list[str], standard_input: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        """
        Invoke ``gh`` once, whether or not it succeeds, with :attr:`token` when set.

        :param arguments: The arguments to pass.
        :param standard_input: What to write to its standard input, if anything.
        :return: The finished process.
        """
        environment = None
        if self.token is not None:
            environment = {**os.environ, GitHubCredentialVariable.GH_TOKEN: self.token}
        return subprocess.run(
            [self.executable, *arguments],
            input=standard_input,
            capture_output=True,
            encoding="utf-8",
            env=environment,
        )
