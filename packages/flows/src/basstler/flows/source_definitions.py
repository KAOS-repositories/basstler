"""
The classes and functions one Python source file defines, found by qualified name from
its syntax tree, without importing it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from functools import cached_property

from basstler.flows.docstring import Docstring
from basstler.python_source_file import PythonSourceFile

type Definition = ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
"""
A statement that defines a class or a function.
"""

LOCALS_PART = "<locals>"
"""
The part Python puts in a qualified name between a function and what it defines.
"""

# %% definitions


@dataclass(frozen=True)
class SourceDefinitions:
    """
    Every class and function one source file defines, by the qualified name Python gives
    it, such as ``PlaceOrder.run``.
    """

    source: PythonSourceFile
    """
    The file read.
    """

    @cached_property
    def text(self) -> str:
        """
        The file's source.
        """
        return self.source.read()

    @cached_property
    def tree(self) -> ast.Module:
        """
        The file's syntax tree.
        """
        return ast.parse(self.text, filename=str(self.source.path))

    @cached_property
    def lines(self) -> tuple[str, ...]:
        """
        The file's lines, the first at index 0.
        """
        return tuple(self.text.splitlines())

    @cached_property
    def by_qualified_name(self) -> dict[str, Definition]:
        """
        Each definition by its qualified name.
        """
        found: dict[str, Definition] = {}
        pending: list[tuple[str, ast.AST]] = [("", self.tree)]
        while pending:
            prefix, node = pending.pop()
            for child in ast.iter_child_nodes(node):
                if not isinstance(child, Definition.__value__):
                    pending.append((prefix, child))
                    continue
                qualified_name = f"{prefix}{child.name}"
                found[qualified_name] = child
                separator = (
                    "." if isinstance(child, ast.ClassDef) else f".{LOCALS_PART}."
                )
                pending.append((f"{qualified_name}{separator}", child))
        return found

    def docstring_of(self, qualified_name: str) -> Docstring | None:
        """
        :return: The docstring of the definition named *qualified_name*, or ``None``
            when it has none or the file defines no such name.
        """
        definition = self.by_qualified_name.get(qualified_name)
        if definition is None:
            return None
        text = ast.get_docstring(definition)
        return None if text is None else Docstring.from_text(text)

    def module_docstring(self) -> Docstring | None:
        """
        :return: The file's own docstring, or ``None`` when it has none.
        """
        text = ast.get_docstring(self.tree)
        return None if text is None else Docstring.from_text(text)

    def line(self, number: int) -> str:
        """
        :param number: A line number, counted from 1.
        :return: That line's text, without its indentation.
        """
        return self.lines[number - 1].strip()
