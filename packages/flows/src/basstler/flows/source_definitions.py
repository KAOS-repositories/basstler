"""
The classes and functions one Python source file defines, found by qualified name from
its syntax tree, without importing it.
"""

from __future__ import annotations

import ast
import inspect
from dataclasses import dataclass
from functools import cached_property

from basstler.flows.docstring import Docstring
from basstler.python_module import SEPARATOR, PythonModule
from basstler.python_source_file import INITIALIZER_STEM, PythonSourceFile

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

    def imported_names(self, module: PythonModule) -> dict[str, PythonModule]:
        """
        :param module: The module this file holds.
        :return: The dotted name each name the file imports stands for, by that name.
        """
        package_parts = (
            module.parts
            if self.source.path.stem == INITIALIZER_STEM
            else module.parts[:-1]
        )
        names: dict[str, PythonModule] = {}
        for statement in ast.walk(self.tree):
            if isinstance(statement, ast.Import):
                for alias in statement.names:
                    imported = PythonModule.from_dotted_name(alias.name)
                    if alias.asname is None:
                        imported = PythonModule(imported.parts[:1])
                    names[alias.asname or imported.dotted_name] = imported
            if isinstance(statement, ast.ImportFrom):
                level = statement.level
                origin = PythonModule(
                    (
                        *(
                            package_parts[: len(package_parts) - level + 1]
                            if level
                            else ()
                        ),
                        *PythonModule.from_dotted_name(statement.module or "").parts,
                    )
                )
                for alias in statement.names:
                    names[alias.asname or alias.name] = PythonModule(
                        (*origin.parts, alias.name)
                    )
        return names

    def attribute_description(self, qualified_name: str) -> str | None:
        """
        :param qualified_name: An attribute of a class, such as ``Question.BUDGET``, or
            of the module.
        :return: The attribute's docstring, else the first text its value holds, or
            ``None`` when it has neither or the file assigns no such attribute.
        """
        owner, _, attribute = qualified_name.rpartition(SEPARATOR)
        definition = self.by_qualified_name.get(owner) if owner else self.tree
        if not isinstance(definition, ast.ClassDef | ast.Module):
            return None
        body = definition.body
        for index, statement in enumerate(body):
            if attribute not in self.assigned_names(statement):
                continue
            following = body[index + 1] if index + 1 < len(body) else None
            if isinstance(following, ast.Expr) and self.is_text(following.value):
                return inspect.cleandoc(following.value.value)
            return next(
                (
                    inspect.cleandoc(node.value)
                    for node in ast.walk(statement)
                    if self.is_text(node)
                ),
                None,
            )
        return None

    @staticmethod
    def assigned_names(statement: ast.stmt) -> frozenset[str]:
        """
        :return: The plain names *statement* assigns, none when it assigns nothing.
        """
        if isinstance(statement, ast.Assign):
            targets = statement.targets
        elif isinstance(statement, ast.AnnAssign):
            targets = [statement.target]
        else:
            return frozenset()
        return frozenset(
            target.id for target in targets if isinstance(target, ast.Name)
        )

    @staticmethod
    def is_text(node: ast.AST) -> bool:
        """
        :return: Whether *node* is a string written in the source.
        """
        return isinstance(node, ast.Constant) and isinstance(node.value, str)

    @staticmethod
    def written_name(expression: ast.expr) -> str:
        """
        :return: The last part of the name *expression* is written with, such as a
            decorator or a base class, without its arguments or type arguments; empty
            for an expression that is no name.
        """
        if isinstance(expression, ast.Call):
            expression = expression.func
        if isinstance(expression, ast.Subscript):
            expression = expression.value
        if isinstance(expression, ast.Attribute):
            return expression.attr
        if isinstance(expression, ast.Name):
            return expression.id
        return ""

    def line(self, number: int) -> str:
        """
        :param number: A line number, counted from 1.
        :return: That line's text, without its indentation.
        """
        return self.lines[number - 1].strip()
