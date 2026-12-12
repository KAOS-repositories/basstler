"""
The branches of a flow's functions that no test runs, which a test has to take before
the flow is complete.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from basstler.flows.branches import Branch
from basstler.flows.flow_file import UntestedBranch
from basstler.flows.flow_view import KeptCall
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.suite_lines import SuiteLines
from basstler.flows.tracing import FlowTrace, ProjectCall

# %% finding them


@dataclass(frozen=True)
class UntestedCode:
    """
    Finds the branches of a flow's functions that no test of the suite runs.
    """

    catalog: SourceCatalog
    """
    The sources the functions are read from.
    """

    suite_lines: SuiteLines
    """
    The lines the whole test suite ran.
    """

    def branches_of(self, trace: FlowTrace) -> dict[UntestedBranch, Path]:
        """
        :return: The file defining the function of each untested branch of the run, its
            steps and conditions, and every function the flow keeps below them, by the
            branch, in the order the run reaches them.
        """
        untested: dict[UntestedBranch, Path] = {}
        functions = {
            (call.path, call.qualified_name): call for call in self.kept(trace)
        }
        for call in functions.values():
            definition = self.catalog.definition_of(call)
            if definition is None:
                continue
            definitions = self.catalog.definitions_of(call.path)
            ran = self.suite_lines.lines_of(call.path) | frozenset(
                trace.ran_lines.get(call.path, ())
            )
            actions = self.catalog.reasons_of(call.path).actions
            for branch in Branch.all_in(definition.body, actions):
                if branch.has_run(ran):
                    continue
                line = branch.statements[0].lineno
                listed = UntestedBranch(
                    function=call.function,
                    line=line,
                    source=definitions.line(line),
                    kind=branch.kind,
                    choice=branch.choice,
                    would_call=Branch.names_called(branch.statements),
                )
                untested[listed] = call.path
        return untested

    def kept(self, trace: FlowTrace) -> Iterator[ProjectCall]:
        """
        :return: The run, then each call it makes with the calls kept below it, those
            outside the project left out.
        """
        yield trace.run
        for call in trace.run.calls:
            yield from self.flattened(KeptCall.from_step(call, self.catalog))

    def flattened(self, kept: KeptCall) -> Iterator[ProjectCall]:
        """
        :return: *kept*'s call and those kept below it, depth first, none outside the
            project.
        """
        if not isinstance(kept.call, ProjectCall):
            return
        yield kept.call
        for below in kept.below:
            yield from self.flattened(below)
