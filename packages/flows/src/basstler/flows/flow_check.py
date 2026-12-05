"""
Checks that a project's flows are complete: every call they show decided as part of the
story or a detail, every decision described, and every branch run by some test.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cached_property
from enum import StrEnum
from pathlib import Path

from basstler.flows.call_reasons import CallDecision, ReasonOpening
from basstler.flows.construct import FlowExample
from basstler.flows.flow_view import CallSelection, KeptCall
from basstler.flows.skeleton import FlowSkeleton
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.suite_lines import SuiteLines, SuiteRun
from basstler.flows.tracing import FlowTrace, FlowTracing, TracedCall
from basstler.flows.untested_code import UntestedCode
from basstler.locations import FileSuffix
from basstler.python_module import PythonModule
from basstler.python_source_file import PythonSourceFile
from basstler.source_comments import CommentMarker


class FindingKind(StrEnum):
    """
    What a flow's source still lacks.
    """

    UNDESCRIBED_FLOW = "undescribed flow"
    """
    A docstring the flow file needs leaves a part out.
    """

    UNDECIDED_CALL = "undecided call"
    """
    A call the flow shows has neither a ``# to`` reason nor ``# detail``.
    """

    UNDESCRIBED_DECISION = "undescribed decision"
    """
    An ``if`` in a function the flow shows has no comment saying what it decides.
    """

    UNTESTED_BRANCH = "untested branch"
    """
    A branch of a function the flow shows that no test runs.
    """


@dataclass(frozen=True)
class FlowCheckFinding:
    """
    One thing a flow's source still lacks, at the line it is missing on.
    """

    kind: FindingKind
    """
    What is missing.
    """

    path: Path
    """
    The file it is missing in.
    """

    line: int
    """
    The line it is missing on.
    """

    source: str
    """
    That line's text.
    """

    instruction: str
    """
    What to write to complete it.
    """

    def text(self, directory: Path) -> str:
        """
        :param directory: The directory the path is shown relative to, when it holds
            the file.
        :return: The finding as ``path:line: source``, with the instruction below it.
        """
        path = self.path.resolve()
        shown = (
            path.relative_to(directory.resolve())
            if path.is_relative_to(directory.resolve())
            else path
        )
        return (
            f"{shown}:{self.line}: {self.source}\n    {self.kind}: {self.instruction}"
        )


# %% the examples


@dataclass(frozen=True)
class DefinedClass:
    """
    A class a test file defines, with the names its bases are written with.
    """

    module: str
    """
    The dotted name of the module defining it.
    """

    name: str
    """
    Its name.
    """

    base_names: tuple[str, ...]
    """
    The last part of each base's name, as written.
    """

    @property
    def location(self) -> str:
        """
        The class as ``<module>:<class>``.
        """
        return f"{self.module}:{self.name}"


@dataclass(frozen=True)
class FlowExampleFinder:
    """
    Finds the flow examples a project's tests define, by reading their source.
    """

    test_paths: tuple[Path, ...]
    """
    The test files and directories searched.
    """

    def examples(self, project_root: Path) -> tuple[str, ...]:
        """
        :param project_root: The directory the examples' modules are named below.
        :return: Each class deriving from :class:`FlowExample` that no other class
            found derives from, as ``<module>:<class>``.
        """
        classes = [
            DefinedClass(
                module=PythonSourceFile(path)
                .module_below(project_root, PythonModule(()))
                .absolute.dotted_name,
                name=node.name,
                base_names=tuple(map(self.base_name, node.bases)),
            )
            for path in self.source_files()
            for node in ast.walk(ast.parse(PythonSourceFile(path).read()))
            if isinstance(node, ast.ClassDef)
        ]
        deriving = [defined for defined in classes if self.derives(defined, classes)]
        extended = {
            base for defined in deriving for base in self.bases_of(defined, classes)
        }
        return tuple(
            defined.location for defined in deriving if defined not in extended
        )

    def source_files(self) -> Iterator[Path]:
        """
        :return: The Python files of the test paths, in a stable order.
        """
        for test_path in self.test_paths:
            if test_path.is_file():
                yield test_path
                continue
            yield from sorted(test_path.rglob(f"*{FileSuffix.PYTHON}"))

    @staticmethod
    def base_name(base: ast.expr) -> str:
        """
        :return: The last part of the name a base class is written with, without its
            type arguments.
        """
        if isinstance(base, ast.Subscript):
            base = base.value
        if isinstance(base, ast.Attribute):
            return base.attr
        if isinstance(base, ast.Name):
            return base.id
        return ""

    @staticmethod
    def bases_of(
        defined: DefinedClass, classes: list[DefinedClass]
    ) -> list[DefinedClass]:
        """
        :return: The classes of *classes* that *defined* extends: each base looked up
            in its own module first, else wherever a class of that name is defined.
        """
        bases: list[DefinedClass] = []
        for base_name in defined.base_names:
            named = [other for other in classes if other.name == base_name]
            local = [other for other in named if other.module == defined.module]
            bases.extend(local or named)
        return bases

    @classmethod
    def derives(cls, defined: DefinedClass, classes: list[DefinedClass]) -> bool:
        """
        :return: Whether *defined* derives from :class:`FlowExample`, through the
            classes of *classes*.
        """
        pending = [defined]
        seen = {defined}
        while pending:
            current = pending.pop()
            if FlowExample.__name__ in current.base_names:
                return True
            for base in cls.bases_of(current, classes):
                if base not in seen:
                    seen.add(base)
                    pending.append(base)
        return False


# %% the check


@dataclass(frozen=True)
class FlowCheck:
    """
    Lists what each flow a project's tests run still lacks.
    """

    test_paths: tuple[Path, ...]
    """
    The project's test files and directories.
    """

    source_roots: tuple[Path, ...]
    """
    The directories holding the project's own code.
    """

    project_root: Path = field(default_factory=Path.cwd)
    """
    The directory the examples' modules are named below.
    """

    @cached_property
    def examples(self) -> tuple[str, ...]:
        """
        The flow examples the tests define, as ``<module>:<class>``.
        """
        return FlowExampleFinder(self.test_paths).examples(self.project_root)

    def findings(self, suite_lines: SuiteLines) -> tuple[FlowCheckFinding, ...]:
        """
        :param suite_lines: The lines the whole test suite ran.
        :return: What every flow example's flow lacks, each finding once.
        """
        catalog = SourceCatalog()
        found: dict[tuple[FindingKind, Path, int], FlowCheckFinding] = {}
        for example in self.examples:
            trace = FlowTracing(example=example, source_roots=self.source_roots).trace()
            for finding in self.flow_findings(trace, catalog, suite_lines):
                found.setdefault(
                    (finding.kind, finding.path.resolve(), finding.line), finding
                )
        return tuple(found.values())

    def suite_lines(self, output_directory: Path) -> SuiteLines:
        """
        :param output_directory: Where each test process writes its lines.
        :return: The lines the whole test suite runs.
        """
        return SuiteRun(
            test_paths=self.test_paths, source_roots=self.source_roots
        ).lines(output_directory)

    def flow_findings(
        self, trace: FlowTrace, catalog: SourceCatalog, suite_lines: SuiteLines
    ) -> Iterator[FlowCheckFinding]:
        """
        :return: What the flow *trace* runs lacks: its docstrings' parts, then for each
            function it shows, its undecided calls and undescribed decisions, then the
            branches no test runs.
        """
        definitions = catalog.definitions_of(trace.run.path)
        skeleton = FlowSkeleton.from_source(definitions, trace.flow_class)
        class_line = definitions.by_qualified_name[trace.flow_class].lineno
        for part in skeleton.missing_parts():
            yield FlowCheckFinding(
                kind=FindingKind.UNDESCRIBED_FLOW,
                path=trace.run.path,
                line=class_line,
                source=definitions.line(class_line),
                instruction=f"write {part}",
            )
        for step_call in trace.run.calls:
            kept = KeptCall(
                call=step_call, below=CallSelection(catalog).kept_below(step_call)
            )
            yield from self.decision_findings(kept, trace, catalog)
        for branch in UntestedCode(catalog, suite_lines).branches_of(trace):
            would_call = (
                f"; it calls {', '.join(branch.would_call)}"
                if branch.would_call
                else ""
            )
            yield FlowCheckFinding(
                kind=FindingKind.UNTESTED_BRANCH,
                path=branch.path,
                line=branch.line,
                source=branch.source,
                instruction=(
                    f"write a test that takes the {branch.kind} side of "
                    f"'{branch.decision}' in {branch.function}{would_call}"
                ),
            )

    def decision_findings(
        self, kept: KeptCall, trace: FlowTrace, catalog: SourceCatalog
    ) -> Iterator[FlowCheckFinding]:
        """
        :return: The ``if`` statements of *kept*'s function that the example reached
            without a comment, then for each call kept below it, whether it is
            undecided and what its own function lacks.
        """
        yield from self.undescribed_ifs(kept.call, trace, catalog)
        for below in kept.below:
            call = below.call
            if call.caller_path is not None and call.call_line is not None:
                reasons = catalog.reasons_of(call.caller_path)
                if reasons.decision_on(call.call_line) is CallDecision.UNDECIDED:
                    yield FlowCheckFinding(
                        kind=FindingKind.UNDECIDED_CALL,
                        path=call.caller_path,
                        line=call.call_line,
                        source=catalog.definitions_of(call.caller_path).line(
                            call.call_line
                        ),
                        instruction=(
                            f"say why {call.function} is called: end the statement "
                            f"with '{CommentMarker.COMMENT} {ReasonOpening.TO}<why>', or "
                            f"with '{CommentMarker.COMMENT} {CallDecision.DETAIL}' when "
                            "it is no part of the story, or put either above it"
                        ),
                    )
            yield from self.decision_findings(below, trace, catalog)

    @staticmethod
    def undescribed_ifs(
        call: TracedCall, trace: FlowTrace, catalog: SourceCatalog
    ) -> Iterator[FlowCheckFinding]:
        """
        :return: The ``if`` statements of the function *call* runs that the example
            reached and no comment above describes.
        """
        if call.outside_the_project:
            return
        definitions = catalog.definitions_of(call.path)
        definition = definitions.by_qualified_name.get(call.qualified_name)
        if definition is None:
            return
        described = {action.line for action in catalog.reasons_of(call.path).actions}
        ran = frozenset(trace.ran_lines.get(call.path, ()))
        for node in ast.walk(definition):
            if not isinstance(node, ast.If) or node.lineno in described:
                continue
            tested = range(node.test.lineno, (node.test.end_lineno or node.lineno) + 1)
            if ran.isdisjoint(tested):
                continue
            yield FlowCheckFinding(
                kind=FindingKind.UNDESCRIBED_DECISION,
                path=call.path,
                line=node.lineno,
                source=definitions.line(node.lineno),
                instruction=(
                    "say what it decides in a comment above it, such as "
                    "'# checks the visitor is a child'"
                ),
            )
