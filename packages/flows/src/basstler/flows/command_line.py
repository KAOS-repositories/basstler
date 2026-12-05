"""
The ``basstler flows`` commands: extracting a flow's file from one of its examples.
"""

from __future__ import annotations

from pathlib import Path

from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.flows.command_names import FlowsCommand
from basstler.flows.extraction import FlowExtraction
from basstler.flows.flow_view import FlowView
from basstler.flows.locations import FlowsLocation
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
) -> FlowsExitCode:
    """
    Trace a flow example and write the file of the flow it runs.

    :param example: The example, as ``<module>:<class>``.
    :param source_root: A directory holding the project's own code; give one per root.
    :param output: The directory flow files are written to.
    :param view: How much of the calls below the steps the file shows.
    """
    report = FlowExtraction(
        tracing=FlowTracing(example=example, source_roots=source_root),
        output_directory=output,
        view=view,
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
