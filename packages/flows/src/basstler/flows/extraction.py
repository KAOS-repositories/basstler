"""
Extracting a flow's file: tracing one of its examples, reading its skeleton and writing
the file a review interface shows.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from basstler.flows.construct import Flow
from basstler.flows.flow_file import FlowFileBuilder
from basstler.flows.flow_view import FlowView
from basstler.flows.suite_lines import SuiteLines
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.skeleton import FlowShapeFinding, FlowSkeleton
from basstler.flows.tracing import FlowTrace, FlowTracing
from basstler.flows.untested_code import UntestedCode
from basstler.locations import FileSuffix
from basstler.text_file import TextFile

# %% the extraction


@dataclass(frozen=True)
class FlowExtractionReport:
    """
    What one extraction wrote and what it noticed.
    """

    path: Path
    """
    The flow file written.
    """

    trace: FlowTrace
    """
    The traced run it was built from.
    """

    shape_findings: tuple[FlowShapeFinding, ...]
    """
    The statements of the flow's run that call anything but its steps and conditions.
    """


@dataclass(frozen=True)
class FlowExtraction:
    """
    Writes the flow file of the flow one example runs.
    """

    tracing: FlowTracing
    """
    The example to trace, and the project's source roots.
    """

    output_directory: Path
    """
    Where flow files are written, such as ``.reviewer/flows``.
    """

    view: FlowView = FlowView.REASONED
    """
    How much of the calls below the steps the file shows.
    """

    suite_lines: SuiteLines | None = None
    """
    The lines the whole test suite ran, to list the branches no test runs.
    """

    def extract(self) -> FlowExtractionReport:
        """
        Trace the example in a process of its own and write the flow's file, named by
        the flow's identifier.

        :return: What was written and noticed.
        """
        trace = self.tracing.trace()
        catalog = SourceCatalog()
        definitions = catalog.definitions_of(trace.run.path)
        skeleton = FlowSkeleton.from_source(definitions, trace.flow_class)
        untested = (
            {}
            if self.suite_lines is None
            else UntestedCode(catalog, self.suite_lines).branches_of(trace)
        )
        flow_file = FlowFileBuilder(
            skeleton=skeleton,
            trace=trace,
            catalog=catalog,
            view=self.view,
            untested_branches=tuple(untested),
        ).build()
        path = (self.output_directory / flow_file.identifier).with_suffix(
            FileSuffix.YAML
        )
        self.output_directory.mkdir(parents=True, exist_ok=True)
        TextFile(path).write(
            flow_file.yaml_text(
                trace.run.function.removesuffix(f".{Flow.run.__name__}")
            )
        )
        return FlowExtractionReport(
            path=path,
            trace=trace,
            shape_findings=skeleton.shape_findings(definitions),
        )
