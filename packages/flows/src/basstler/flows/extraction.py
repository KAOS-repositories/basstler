"""
Extracting a flow's file: tracing one of its examples, reading its skeleton and writing
the file a review interface shows.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from basstler.flows.flow_file import FlowFile, FlowFileBuilder, SourceCatalog
from basstler.flows.skeleton import FlowShapeFinding, FlowSkeleton
from basstler.flows.tracing import FlowTrace, FlowTracing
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

    flow_file: FlowFile
    """
    What it holds.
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

    def extract(self) -> FlowExtractionReport:
        """
        Trace the example in a process of its own and write the flow's file, named by
        the flow's identifier.

        :return: What was written and noticed.
        """
        trace = self.tracing.traced()
        catalog = SourceCatalog()
        definitions = catalog.definitions_of(trace.flow_path)
        skeleton = FlowSkeleton.from_source(definitions, trace.flow_class)
        flow_file = FlowFileBuilder(
            skeleton=skeleton, trace=trace, catalog=catalog
        ).flow_file()
        path = (self.output_directory / flow_file.identifier).with_suffix(
            FileSuffix.YAML
        )
        self.output_directory.mkdir(parents=True, exist_ok=True)
        TextFile(path).write(
            flow_file.yaml_text(trace.run.function.removesuffix(".run"))
        )
        return FlowExtractionReport(
            path=path,
            flow_file=flow_file,
            trace=trace,
            shape_findings=skeleton.shape_findings(definitions),
        )
