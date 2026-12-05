"""
The sources a flow file is built from, each read once: their definitions, the reasons
their comments give for calls, and what their functions return.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from basstler.flows.call_reasons import CallReasons
from basstler.flows.docstring import SENTENCE_END, ReturnText, SphinxReference
from basstler.flows.source_definitions import Definition, SourceDefinitions
from basstler.flows.tracing import DefinedCall, TracedCall
from basstler.locations import FileSuffix
from basstler.python_module import SEPARATOR, PythonModule
from basstler.python_source_file import INITIALIZER_STEM, PythonSourceFile

# %% the catalog


@dataclass
class SourceCatalog:
    """
    The definitions and call reasons of every source file a build reads.
    """

    definitions: dict[Path, SourceDefinitions] = field(default_factory=dict)
    """
    Each file's definitions.
    """

    reasons: dict[Path, CallReasons] = field(default_factory=dict)
    """
    Each file's call reasons and actions.
    """

    def definitions_of(self, path: Path) -> SourceDefinitions:
        """
        :return: The definitions of the file at *path*.
        """
        if path not in self.definitions:
            self.definitions[path] = SourceDefinitions(PythonSourceFile(path))
        return self.definitions[path]

    def reasons_of(self, path: Path) -> CallReasons:
        """
        :return: The call reasons and actions of the file at *path*.
        """
        if path not in self.reasons:
            self.reasons[path] = CallReasons.from_source(self.definitions_of(path))
        return self.reasons[path]

    def definition_of(self, call: TracedCall) -> Definition | None:
        """
        :return: The definition of the function *call* is shown as, or ``None`` when no
            function of the project stands for it or its file defines none of that name.
        """
        if not isinstance(call, DefinedCall):
            return None
        return self.definitions_of(call.path).by_qualified_name.get(call.qualified_name)

    def reason_for(self, call: TracedCall) -> str | None:
        """
        :return: The reason the caller gives for *call*, or ``None``.
        """
        if call.caller_path is None or call.call_line is None:
            return None
        return self.reasons_of(call.caller_path).story_reasons.get(call.call_line)

    def return_text_of(self, call: TracedCall) -> ReturnText | None:
        """
        :return: What the function of *call* returns, or what its return points to, or
            ``None`` when no function of the project stands for it or its docstring
            describes no return.
        """
        if not isinstance(call, DefinedCall):
            return None
        docstring = self.definitions_of(call.path).docstring_of(call.qualified_name)
        if docstring is None or docstring.return_description is None:
            return None
        description = docstring.return_description
        reference = SphinxReference.pointed_to(
            SENTENCE_END.split(description, maxsplit=1)[0]
        )
        if reference is not None:
            description = self.referenced_text(call, reference) or description
        return ReturnText.from_description(description)

    def referenced_text(
        self, call: DefinedCall, reference: SphinxReference
    ) -> str | None:
        """
        :return: The description of the attribute *reference* names in the module of
            *call*, or ``None`` when no module under its source root defines it.
        """
        imported = self.definitions_of(call.path).imported_names(call.module)
        written = PythonModule.from_dotted_name(reference.target)
        first, *rest = written.parts
        candidates = [PythonModule((*call.module.parts, *written.parts)), written]
        if first in imported:
            candidates.insert(0, PythonModule((*imported[first].parts, *rest)))
        for candidate in candidates:
            for split in range(len(candidate.parts) - 1, 0, -1):
                module_file = self.module_file(
                    call.source_root, PythonModule(candidate.parts[:split])
                )
                if module_file is None:
                    continue
                described = self.definitions_of(module_file).attribute_description(
                    SEPARATOR.join(candidate.parts[split:])
                )
                if described is not None:
                    return described
        return None

    @staticmethod
    def module_file(source_root: Path, module: PythonModule) -> Path | None:
        """
        :return: The file holding *module* below *source_root*, or ``None``.
        """
        directory = source_root / module.path
        return next(
            (
                path
                for path in (
                    directory.with_suffix(FileSuffix.PYTHON),
                    directory / f"{INITIALIZER_STEM}{FileSuffix.PYTHON}",
                )
                if path.is_file()
            ),
            None,
        )
