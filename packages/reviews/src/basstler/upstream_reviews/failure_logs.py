"""
The log behind a check a pull request did not pass, and the excerpt of it a report
quotes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, StrEnum

from basstler.class_property import classproperty
from basstler.github.pull_request_models import (
    CheckResult,
    CheckStatus,
)
from basstler.github.repository import Repository
from basstler.github.rest_models import CheckRunAnnotation
from basstler.github.states import CheckOutcome
from basstler.regular_expression import (
    Anchor,
    CharacterClass,
    CharacterRange,
    CharacterSet,
    RegularExpression,
)
from basstler.upstream_reviews.clients import (
    JobOutputReader,
)

# %% the log behind a failed check


class LogFormatting(Enum):
    """
    What gets written around a log line's text that does not survive being quoted.
    """

    TERMINAL_ESCAPE = RegularExpression.sequence(
        "\x1b[",
        CharacterSet.any_of(CharacterRange.ASCII_DIGIT, ";").zero_or_more(),
        CharacterRange.ASCII_LETTER,
    ).compiled()
    r"""
    The colour a test runner writes around its own output.

    >>> LogFormatting.TERMINAL_ESCAPE.value.findall("\x1b[31;1mFAILED\x1b[0m")
    ['\x1b[31;1m', '\x1b[0m']
    """

    TIMESTAMP = RegularExpression.sequence(
        Anchor.LINE_START,
        CharacterClass.NON_WHITESPACE.one_or_more(),
        "Z ",
    ).compiled()
    """
    The timestamp a runner writes in front of every line it records.

    >>> LogFormatting.TIMESTAMP.value.findall("2026-11-23T00:11:26.1Z FAILED")
    ['2026-11-23T00:11:26.1Z ']
    """

    @classmethod
    def remove_from(cls, line: str) -> str:
        """
        :param line: One line of a job log.
        :return: The line's text alone.
        """
        for formatting in cls:
            line = formatting.value.sub("", line)
        return line


class LogMarker(StrEnum):
    """
    The lines in a runner's log that say where a failure is described.
    """

    PYTEST_SUMMARY = "short test summary info"
    """
    Opens pytest's own list of what failed, which is the answer wherever there is one.
    """

    ERROR_ANNOTATION = "##[error]"
    """
    Marks a line the runner itself flagged, which is all a job that died before pytest
    leaves behind.
    """


@dataclass(frozen=True)
class FailedJob:
    """
    The Actions job behind a check that did not pass.
    """

    identifier: int
    """
    The job's own number, which is what a log read asks for.
    """

    @classproperty
    def identifier_group(cls) -> str:
        """
        What the job's number is called inside :attr:`link_pattern`.
        """
        return "identifier"

    @classproperty
    def link_pattern(cls) -> re.Pattern[str]:
        """
        Where a check's own output link carries the job that produced it.

        >>> pattern = FailedJob.link_pattern
        >>> link = pattern.search("https://github.com/o/r/actions/runs/123/job/456")
        >>> link[FailedJob.identifier_group]
        '456'
        """
        digits = CharacterSet.any_of(CharacterRange.ASCII_DIGIT).one_or_more()
        return RegularExpression.sequence(
            "/actions/runs/",
            digits,
            "/job/",
            digits.captured_as(cls.identifier_group),
        ).compiled()

    @classmethod
    def behind(cls, result: CheckResult) -> FailedJob | None:
        """
        Find the job a check's output link points at.

        A commit's checks also include statuses posted by services that are not Actions at all,
        and those link somewhere with no job behind them.

        :param result: The check to locate.
        :return: The job, or ``None`` where the link names none.
        """
        match = cls.link_pattern.search(result.target_url)
        if match is None:
            return None
        return cls(int(match.group(cls.identifier_group)))


class FailureLogSource(StrEnum):
    """
    What a failed job's excerpt was read from, as the report names it.
    """

    JOB_LOG = "its log"
    """
    The job's own log, which this credential may read.
    """

    CHECK_ANNOTATIONS = "its check run's annotations; its log is not readable here"
    """
    The lines the job's check run flagged, read where its log is refused.
    """

    NOTHING_READABLE = "nothing: neither its log nor its annotations are readable here"
    """
    Neither could be read, so only the check's own link is left.
    """

    @property
    def note(self) -> str:
        """:return: The line a report puts above a failure read from this source."""
        return f"_Read from {self}._"


@dataclass(frozen=True)
class FailureLog:
    """
    The part of what a failed job left behind that says what went wrong.
    """

    check_name: str
    """
    The check whose job this came from.
    """

    lines: list[str]
    """
    The excerpt, oldest line first, with the runner's timestamps taken off.
    """

    source: FailureLogSource = FailureLogSource.JOB_LOG
    """
    What the excerpt was read from.
    """

    @classproperty
    def line_limit(cls) -> int:
        """
        How many lines of one job's log the report is willing to quote.
        """
        return 40

    @classmethod
    def excerpt(cls, check_name: str, log: str) -> FailureLog:
        """
        Cut one whole job log down to the lines worth reading.

        pytest's own summary is preferred where the job ran that far, the runner's error
        annotations where it did not, and the log's last lines where neither marker
        appears at all. A runner's timestamps and a test runner's colour both come off,
        since neither survives being quoted under the check that produced it.

        :param check_name: The check the job reported for.
        :param log: The job log, exactly as the runner recorded it.
        :return: The excerpt.
        """
        lines = [LogFormatting.remove_from(line) for line in log.splitlines()]
        summary = cls._from_marker(lines, LogMarker.PYTEST_SUMMARY)
        if summary:
            ended = cls._until_marker(summary, LogMarker.ERROR_ANNOTATION)
            return cls(check_name, ended[: cls.line_limit])
        annotations = [line for line in lines if LogMarker.ERROR_ANNOTATION in line]
        if annotations:
            return cls(check_name, annotations[: cls.line_limit])
        return cls(check_name, lines[-cls.line_limit :])

    @classmethod
    def from_annotations(
        cls, check_name: str, annotations: list[CheckRunAnnotation] | None
    ) -> FailureLog:
        """
        :param check_name: The check the job reported for.
        :param annotations: The lines its check run flagged, ``None`` when they could
            not be read.
        :return: The excerpt they make, or an empty one read from nothing.
        """
        if annotations is None:
            return cls(check_name, [], FailureLogSource.NOTHING_READABLE)
        return cls(
            check_name,
            [annotation.quoted_line for annotation in annotations][: cls.line_limit],
            FailureLogSource.CHECK_ANNOTATIONS,
        )

    @staticmethod
    def _from_marker(lines: list[str], marker: LogMarker) -> list[str]:
        """
        :param lines: The log's lines.
        :param marker: What opens the part worth keeping.
        :return: That line and everything after it, empty where it never appears.
        """
        for index, line in enumerate(lines):
            if marker in line:
                return lines[index:]
        return []

    @staticmethod
    def _until_marker(lines: list[str], marker: LogMarker) -> list[str]:
        """
        Stop where the failure has been stated, before the steps that run afterwards.

        :param lines: The lines kept so far.
        :param marker: What the runner writes once the step has failed.
        :return: Everything through that line, or all of them where it never appears.
        """
        for index, line in enumerate(lines):
            if marker in line:
                return lines[: index + 1]
        return lines


@dataclass
class FailureLogReader:
    """
    Reads what the job behind every check a pull request did not pass left behind.
    """

    failed_jobs: JobOutputReader
    """
    How one job's log is fetched.
    """

    upstream_repository: Repository
    """
    The repository whose jobs are read.
    """

    def read(self, checks: CheckStatus | None) -> list[FailureLog]:
        """
        Excerpt what each failed check's job left behind: its log where this credential
        may read it, else its check run's annotations.

        A check still running has no failure to describe, and one whose link names no
        job has nothing to read, so both are left out rather than reported empty.

        :param checks: The head commit's checks, where it reported any.
        :return: One excerpt per failed check with a job behind it.
        """
        if checks is None:
            return []
        excerpts = []
        for result in checks.unsuccessful:
            if result.outcome is CheckOutcome.PENDING:
                continue
            job = FailedJob.behind(result)
            if job is None:
                continue
            excerpts.append(self.excerpt(result.name, job))
        return excerpts

    def excerpt(self, check_name: str, job: FailedJob) -> FailureLog:
        """
        :param check_name: The check the job reported for.
        :param job: The job.
        :return: The excerpt of its log, else of its check run's annotations.
        """
        log = self.failed_jobs.read_job_log(self.upstream_repository, job.identifier)
        if log is not None:
            return FailureLog.excerpt(check_name, log)
        return FailureLog.from_annotations(
            check_name,
            self.failed_jobs.read_check_annotations(
                self.upstream_repository, job.identifier
            ),
        )
