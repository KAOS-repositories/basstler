"""
A flow's skeleton - its description, steps and conditions - read from the syntax tree of
the file defining it, without importing it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from basstler.flows.construct import Flow, condition, step
from basstler.flows.docstring import Docstring
from basstler.flows.exceptions import FlowNotDefined, FlowRunInherited
from basstler.flows.source_definitions import SourceDefinitions

SELF = "self"
"""
The name a method's own instance is bound to.
"""

# %% the header fields


class FlowField(StrEnum):
    """
    The fields of a flow's docstring that say how it is started and what it takes and
    gives.
    """

    TRIGGER = "trigger"
    """
    How the flow is started: a command, an endpoint, a schedule.
    """

    INPUT = "input"
    """
    The flow's first input.
    """

    OUTPUT = "output"
    """
    The flow's final output.
    """

    TAGS = "tags"
    """
    Words to filter flows by, separated by commas.
    """


TAG_SEPARATOR = ","
"""
What separates the words of the :attr:`FlowField.TAGS` field.
"""

# %% steps and conditions


@dataclass(frozen=True)
class FlowMethod:
    """
    A method of a flow marked as a step or a condition, with its docstring.
    """

    method_name: str
    """
    The method's name, such as ``price_the_basket``.
    """

    docstring: Docstring
    """
    What the method's docstring says.
    """

    @property
    def identifier(self) -> str:
        """
        The method's name in lower case words joined by hyphens.
        """
        return self.method_name.strip("_").replace("_", "-").lower()

    @property
    def title(self) -> str:
        """
        The method's name as words, the first capitalised.
        """
        words = self.method_name.strip("_").replace("_", " ")
        return words[:1].upper() + words[1:]


@dataclass(frozen=True)
class FlowShapeFinding:
    """
    A statement of a flow's run that calls something other than its steps and
    conditions, so the skeleton cannot show it.
    """

    line: int
    """
    The statement's first line.
    """

    statement: str
    """
    The statement's source text.
    """


# %% the skeleton


@dataclass(frozen=True)
class FlowSkeleton:
    """
    What a flow is and which steps and conditions its run is made of, as its source
    declares them.
    """

    class_name: str
    """
    The flow class's qualified name.
    """

    docstring: Docstring
    """
    The flow class's docstring.
    """

    steps: tuple[FlowMethod, ...]
    """
    Its steps, in the order its run first calls them, followed by any it never names.
    """

    conditions: tuple[FlowMethod, ...]
    """
    Its conditions, in the order its run first calls them.
    """

    run: ast.FunctionDef
    """
    The syntax tree of its run.
    """

    @classmethod
    def from_source(cls, definitions: SourceDefinitions, class_name: str) -> Self:
        """
        :param definitions: The definitions of the file defining the flow.
        :param class_name: The flow class's qualified name.
        :raises FlowNotDefined: If the file defines no such flow.
        :raises FlowRunInherited: If the flow does not define its own run.
        """
        flow_class = definitions.by_qualified_name.get(class_name)
        if not isinstance(flow_class, ast.ClassDef):
            raise FlowNotDefined(class_name=class_name, path=definitions.source.path)
        methods = {
            method.name: method
            for method in flow_class.body
            if isinstance(method, ast.FunctionDef)
        }
        run = methods.get(Flow.run.__name__)
        if run is None:
            raise FlowRunInherited(class_name=class_name, path=definitions.source.path)
        called = cls.called_method_names(run)
        order = called + [name for name in methods if name not in called]
        marked = {
            marker: tuple(
                FlowMethod(
                    method_name=name,
                    docstring=definitions.docstring_of(f"{class_name}.{name}")
                    or Docstring(summary=""),
                )
                for name in order
                if cls.is_marked(methods.get(name), marker)
            )
            for marker in (step.__name__, condition.__name__)
        }
        return cls(
            class_name=class_name,
            docstring=definitions.docstring_of(class_name) or Docstring(summary=""),
            steps=marked[step.__name__],
            conditions=marked[condition.__name__],
            run=run,
        )

    @staticmethod
    def called_method_names(function: ast.FunctionDef) -> list[str]:
        """
        :return: The names of the methods of ``self`` *function* calls, each once, in
            the order the calls are made.
        """
        return list(
            dict.fromkeys(
                SkeletonCall.method_name(call)
                for call in SkeletonCall.own_calls_in([function])
            )
        )

    @staticmethod
    def is_marked(method: ast.FunctionDef | None, marker: str) -> bool:
        """
        :return: Whether *method* is decorated with the marker named *marker*.
        """
        if method is None:
            return False
        return any(
            (isinstance(decorator, ast.Name) and decorator.id == marker)
            or (isinstance(decorator, ast.Attribute) and decorator.attr == marker)
            for decorator in method.decorator_list
        )

    @property
    def method_names(self) -> frozenset[str]:
        """
        The names of every step and condition.
        """
        return frozenset(method.method_name for method in self.steps + self.conditions)

    def step_named(self, method_name: str) -> FlowMethod | None:
        """
        :return: The step whose method is *method_name*, or ``None``.
        """
        return next((s for s in self.steps if s.method_name == method_name), None)

    def condition_named(self, method_name: str) -> FlowMethod | None:
        """
        :return: The condition whose method is *method_name*, or ``None``.
        """
        return next((c for c in self.conditions if c.method_name == method_name), None)

    def missing_parts(self) -> tuple[str, ...]:
        """
        :return: The parts a flow file needs that the flow's docstrings leave out, in
            the order the file shows them.
        """
        fields = self.docstring.fields
        return (
            (("summary",) if not self.docstring.summary else ())
            + tuple(
                field
                for field in (FlowField.INPUT, FlowField.OUTPUT)
                if field not in fields
            )
            + (("steps",) if not self.steps else ())
            + tuple(
                f"the summary of {step.method_name}"
                for step in self.steps
                if not step.docstring.summary
            )
        )

    def shape_findings(
        self, definitions: SourceDefinitions
    ) -> tuple[FlowShapeFinding, ...]:
        """
        :param definitions: The definitions of the file defining the flow.
        :return: The statements of the run that call anything but its steps and
            conditions.
        """
        statements = sorted(
            (
                statement
                for statement in ast.walk(self.run)
                if isinstance(statement, ast.stmt) and statement is not self.run
            ),
            key=lambda statement: statement.lineno,
        )
        return tuple(
            FlowShapeFinding(
                line=statement.lineno, statement=definitions.line(statement.lineno)
            )
            for statement in statements
            if not all(
                SkeletonCall.method_name(node) in self.method_names
                for part in SkeletonCall.header_of(statement)
                for node in ast.walk(part)
                if isinstance(node, ast.Call)
            )
        )


# %% reading calls


class SkeletonCall:
    """
    Reads which method of ``self`` a call in a run calls.
    """

    @staticmethod
    def method_name(call: ast.Call) -> str | None:
        """
        :return: The name of the method of ``self`` *call* calls, or ``None`` when it
            calls anything else.
        """
        function = call.func
        if (
            isinstance(function, ast.Attribute)
            and isinstance(function.value, ast.Name)
            and function.value.id == SELF
        ):
            return function.attr
        return None

    @staticmethod
    def header_of(statement: ast.stmt) -> list[ast.AST]:
        """
        :return: The parts of *statement* that are its own, without the statements it
            holds: a compound statement's test, iterable, context managers or subject,
            nothing of a ``try`` or a definition, and a simple statement whole.
        """
        if isinstance(statement, ast.If | ast.While):
            return [statement.test]
        if isinstance(statement, ast.For | ast.AsyncFor):
            return [statement.iter]
        if isinstance(statement, ast.With | ast.AsyncWith):
            return [item.context_expr for item in statement.items]
        if isinstance(statement, ast.Match):
            return [statement.subject]
        if isinstance(
            statement,
            ast.Try
            | ast.TryStar
            | ast.FunctionDef
            | ast.AsyncFunctionDef
            | ast.ClassDef,
        ):
            return []
        return [statement]

    @classmethod
    def own_calls_in(cls, parts: list[ast.AST]) -> list[ast.Call]:
        """
        :return: The calls of ``self``'s methods in *parts*, in the order they are made:
            a call ends after the calls in its arguments.
        """
        calls = [
            node
            for part in parts
            for node in ast.walk(part)
            if isinstance(node, ast.Call) and cls.method_name(node) is not None
        ]
        return sorted(
            calls, key=lambda call: (call.end_lineno or 0, call.end_col_offset or 0)
        )
