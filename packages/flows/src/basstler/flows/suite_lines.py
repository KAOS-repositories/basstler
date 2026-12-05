"""
The lines of the project's code a whole test suite runs, recorded by a pytest plugin
loaded with ``-p basstler.flows.suite_lines``.

The module defines pytest's hook functions without importing pytest, which the flows
do not depend on.
"""

from __future__ import annotations

import json
import subprocess
import sys
from contextlib import ExitStack
from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Any, Self

from basstler.flows.environment import PytestWorkerVariable
from basstler.flows.exceptions import SuiteLinesWithoutSourceRoot, SuiteRunFailed
from basstler.flows.tracing import LineRecorder
from basstler.json_model import ValidatedJSONModel
from basstler.locations import FileSuffix
from basstler.text_file import UTF_8, TextFile

CONTROLLING_PROCESS = "main"
"""
What names the file of the process that starts pytest's workers, or runs alone.
"""


class PytestExitCode(IntEnum):
    """
    The exit statuses of pytest that still leave a full record of the lines run.
    """

    ALL_PASSED = 0
    """
    Every test passed.
    """

    SOME_FAILED = 1
    """
    Some tests failed; every test still ran.
    """

    NONE_COLLECTED = 5
    """
    No test was found.
    """


class SuiteLinesOption(StrEnum):
    """
    The command-line options the plugin adds to pytest.
    """

    OUTPUT = "--flows-suite-lines"
    """
    The directory each test process writes the lines it ran to.
    """

    SOURCE_ROOT = "--flows-source-root"
    """
    A directory holding the project's own code; given once per root.
    """


# %% the lines


class SuiteLines(ValidatedJSONModel):
    """
    The lines of each project file that ran in any test of a suite.
    """

    ran_lines: dict[Path, tuple[int, ...]] = field(default_factory=dict)
    """
    The lines that ran, by the file's resolved path.
    """

    @classmethod
    def read_directory(cls, directory: Path) -> Self:
        """
        :return: The lines every test process wrote to *directory*, together.
        """
        merged: dict[Path, set[int]] = {}
        for path in sorted(directory.glob(f"*{FileSuffix.JSON}")):
            written = cls.from_json(json.loads(TextFile(path).read()))
            for file, lines in written.ran_lines.items():
                merged.setdefault(file, set()).update(lines)
        return cls(
            ran_lines={file: tuple(sorted(lines)) for file, lines in merged.items()}
        )

    def lines_of(self, path: Path) -> frozenset[int]:
        """
        :return: The lines of *path* any test ran.
        """
        return frozenset(self.ran_lines.get(path.resolve(), ()))


@dataclass(frozen=True)
class SuiteRun:
    """
    Runs a project's whole test suite with the plugin, in the interpreter running
    basstler.
    """

    test_paths: tuple[Path, ...]
    """
    The test files and directories pytest is given.
    """

    source_roots: tuple[Path, ...]
    """
    The directories holding the project's own code.
    """

    def lines(self, output_directory: Path) -> SuiteLines:
        """
        :param output_directory: Where each test process writes its lines.
        :return: The lines the whole suite ran, failing tests included.
        :raises SuiteRunFailed: If pytest could not run the suite.
        """
        root_options = [
            argument
            for root in self.source_roots
            for argument in (SuiteLinesOption.SOURCE_ROOT, str(root))
        ]
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-p",
                __name__,
                SuiteLinesOption.OUTPUT,
                str(output_directory),
                *root_options,
                *(str(path) for path in self.test_paths),
            ],
            capture_output=True,
            encoding=UTF_8,
            check=False,
        )
        if completed.returncode not in PytestExitCode:
            raise SuiteRunFailed(
                status=completed.returncode,
                detail=completed.stdout + completed.stderr,
                test_paths=self.test_paths,
            )
        return SuiteLines.read_directory(output_directory)


# %% the plugin


@dataclass
class SuiteLineRecording:
    """
    Records the lines one test process runs, from pytest's configuration to its end.
    """

    recorder: LineRecorder
    """
    What records the lines.
    """

    output: Path
    """
    The file the lines are written to.
    """

    monitoring: ExitStack = field(default_factory=ExitStack)
    """
    Ends the monitoring.
    """

    def pytest_unconfigure(self, config: Any) -> None:
        """
        Stop recording and write the lines that ran.
        """
        self.monitoring.close()
        self.output.parent.mkdir(parents=True, exist_ok=True)
        lines = SuiteLines(
            ran_lines={
                Path(name).resolve(): tuple(sorted(lines))
                for name, lines in sorted(self.recorder.ran_lines.items())
            }
        )
        TextFile(self.output).write(json.dumps(lines.to_json()))


def pytest_addoption(parser: Any) -> None:
    """
    Add the plugin's options to pytest's command line.
    """
    parser.addoption(
        SuiteLinesOption.OUTPUT,
        help="Write the lines of the source roots every test ran to this directory.",
    )
    parser.addoption(
        SuiteLinesOption.SOURCE_ROOT,
        action="append",
        default=[],
        help="A directory holding the project's own code; give one per root.",
    )


def pytest_configure(config: Any) -> None:
    """
    Start recording the lines that run, when an output directory is given.

    :raises SuiteLinesWithoutSourceRoot: If no source root is given with it.
    """
    output = config.getoption(SuiteLinesOption.OUTPUT)
    if output is None:
        return
    source_roots = config.getoption(SuiteLinesOption.SOURCE_ROOT)
    if not source_roots:
        raise SuiteLinesWithoutSourceRoot(output=Path(output))
    recorder = LineRecorder(
        source_roots=tuple(Path(root).resolve() for root in source_roots)
    )
    process = PytestWorkerVariable.WORKER.read() or CONTROLLING_PROCESS
    recording = SuiteLineRecording(
        recorder=recorder,
        output=(Path(output) / process).with_suffix(FileSuffix.JSON),
    )
    recording.monitoring.enter_context(recorder.monitoring())
    config.pluginmanager.register(recording)
