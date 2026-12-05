"""
The ``basstler flows`` commands: extracting a flow's file from one of its examples, and
checking what the project's flows still lack.
"""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.flows.command_names import FlowsCommand
from basstler.flows.extraction import FlowExtraction
from basstler.flows.flow_check import FlowCheck
from basstler.flows.flow_view import FlowView
from basstler.flows.locations import FlowsLocation
from basstler.flows.suite_lines import SuiteLines
from basstler.flows.tracing import FlowTracing
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""

# %% exit statuses


class FlowsExitCode(ExitCode):
    """
    What a ``basstler flows`` command's exit status means.
    """

    SUCCESS = 0
    """
    The command did what it was asked.
    """

    FLOW_INCOMPLETE = 3
    """
    A flow still lacks a comment, a docstring or a test, as the command listed.
    """


# %% the commands

flows_app = App(
    name=FlowsCommand.group,
    help="Read use cases and flows written as Python into the files a review shows.",
)
"""
The ``flows`` command group.
"""


@flows_app.command(name=FlowsCommand.EXTRACT)
def extract(
    example: str,
    *,
    source_root: tuple[Path, ...],
    output: Path = FlowsLocation.FLOW_FILES,
    view: FlowView = FlowView.REASONED,
    suite_lines: Path | None = None,
) -> FlowsExitCode:
    """
    Trace a flow example and write the file of the flow it runs.

    :param example: The example, as ``<module>:<class>``.
    :param source_root: A directory holding the project's own code; give one per root.
    :param output: The directory flow files are written to.
    :param view: How much of the calls below the steps the file shows.
    :param suite_lines: A directory the suite's lines were recorded to by running
        pytest with ``-p basstler.flows.suite_lines``, to list the branches no test
        runs.
    """
    report = FlowExtraction(
        tracing=FlowTracing(example=example, source_roots=source_root),
        output_directory=output,
        view=view,
        suite_lines=None
        if suite_lines is None
        else SuiteLines.read_directory(suite_lines),
    ).extract()
    logger.info(
        f"Wrote {report.path}: {report.trace.run.calls_counted()} calls traced."
    )
    for finding in report.shape_findings:
        logger.warning(
            f"Line {finding.line} of the run calls more than steps and conditions: "
            f"{finding.statement}"
        )
    return FlowsExitCode.SUCCESS


@flows_app.command(name=FlowsCommand.CHECK)
def check(
    *,
    source_root: tuple[Path, ...],
    test_path: tuple[Path, ...] = (FlowsLocation.TESTS,),
    suite_lines: Path | None = None,
) -> FlowsExitCode:
    """
    List what the flows the project's tests run still lack: a decision on each call
    they show, a comment above each ``if``, the docstrings, and a test for each branch.

    :param source_root: A directory holding the project's own code; give one per root.
    :param test_path: A test file or directory; give one per path.
    :param suite_lines: A directory the suite's lines were recorded to by running
        pytest with ``-p basstler.flows.suite_lines``; the suite is run when not given.
    """
    flow_check = FlowCheck(test_paths=test_path, source_roots=source_root)
    if not flow_check.examples:
        logger.info("The tests define no flow example to check.")
        return FlowsExitCode.SUCCESS
    with TemporaryDirectory() as directory:
        lines = (
            flow_check.suite_lines(Path(directory))
            if suite_lines is None
            else SuiteLines.read_directory(suite_lines)
        )
        findings = flow_check.findings(lines)
    for finding in findings:
        logger.info(finding.text(Path.cwd()))
    if findings:
        logger.warning(f"{len(findings)} items are left before the flows are complete.")
        return FlowsExitCode.FLOW_INCOMPLETE
    logger.info("Every flow is complete.")
    return FlowsExitCode.SUCCESS


if __name__ == "__main__":
    flows_app()
