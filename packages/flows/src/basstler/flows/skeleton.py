"""
A flow's skeleton - its description, steps and conditions - read from the syntax tree of
the file defining it, without importing it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from enum import StrEnum
from collections.abc import Iterable
from typing import Self

from basstler.flows.construct import Flow, condition, step
from basstler.flows.docstring import Docstring
from basstler.flows.exceptions import FlowNotDefined, FlowRunInherited
from basstler.flows.source_definitions import SourceDefinitions

SELF = "self"
"""
The name a method's own instance is bound to.
"""

# %% what a flow file needs


class FlowPart(StrEnum):
    """
    The parts of a flow its file needs from its docstrings, as a refusal names them.
    """

    SUMMARY = "the summary of its docstring"
    """
    The first paragraph of the flow class's docstring.
    """

    INPUT = "the :param: describing its run's input"
    """
    What its run's docstring says the flow takes.
    """

    OUTPUT = "the :return: of its run"
    """
    What its run's docstring says the flow gives.
    """

    STEP_SUMMARY = "the summary of {method_name}"
    """
    The first paragraph of a step's docstring, the step's method named in its place.
    """

    STEPS = "a step"
    """
    At least one method marked :func:`step`.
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

    run_docstring: Docstring
    """
    The docstring of its run, which describes the flow's input and output.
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
        called = list(
            dict.fromkeys(call.method_name for call in SelfMethodCall.find_all([run]))
        )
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
            run_docstring=definitions.docstring_of(f"{class_name}.{run.name}")
            or Docstring(summary=""),
            steps=marked[step.__name__],
            conditions=marked[condition.__name__],
            run=run,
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
        return next(
            (step for step in self.steps if step.method_name == method_name), None
        )

    def condition_named(self, method_name: str) -> FlowMethod | None:
        """
        :return: The condition whose method is *method_name*, or ``None``.
        """
        return next(
            (
                condition
                for condition in self.conditions
                if condition.method_name == method_name
            ),
            None,
        )

    @property
    def input_description(self) -> str | None:
        """
        What the run's docstring says its input is, or ``None``.
        """
        parameters = [*self.run.args.posonlyargs, *self.run.args.args][1:]
        if not parameters:
            return None
        return self.run_docstring.parameter_description(parameters[0].arg)

    def missing_parts(self) -> tuple[str, ...]:
        """
        :return: The parts a flow file needs that the flow's docstrings leave out, in
            the order the file shows them.
        """
        return (
            ((FlowPart.SUMMARY,) if not self.docstring.summary else ())
            + ((FlowPart.INPUT,) if self.input_description is None else ())
            + (
                (FlowPart.OUTPUT,)
                if self.run_docstring.return_description is None
                else ()
            )
            + ((FlowPart.STEPS,) if not self.steps else ())
            + tuple(
                FlowPart.STEP_SUMMARY.format(method_name=step.method_name)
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
                own_call is not None and own_call.method_name in self.method_names
                for own_call in map(
                    SelfMethodCall.read, StatementHeader(statement).every_call
                )
            )
        )


# %% reading calls


@dataclass(frozen=True)
class SelfMethodCall:
    """
    A call, in a flow's source, of a method of the flow's own instance.
    """

    call: ast.Call
    """
    The call's syntax tree.
    """

    method_name: str
    """
    The name of the method called.
    """

    @classmethod
    def read(cls, call: ast.Call) -> Self | None:
        """
        :return: *call* as a call of a method of ``self``, or ``None`` when it calls
            anything else.
        """
        function = call.func
        if (
            isinstance(function, ast.Attribute)
            and isinstance(function.value, ast.Name)
            and function.value.id == SELF
        ):
            return cls(call=call, method_name=function.attr)
        return None

    @classmethod
    def find_all(cls, parts: Iterable[ast.AST]) -> list[Self]:
        """
        :return: The calls of ``self``'s methods in *parts*, in the order they are made:
            a call ends after the calls in its arguments.
        """
        found = [
            own_call
            for part in parts
            for node in ast.walk(part)
            if isinstance(node, ast.Call) and (own_call := cls.read(node)) is not None
        ]
        return sorted(
            found,
            key=lambda own_call: (
                own_call.call.end_lineno or 0,
                own_call.call.end_col_offset or 0,
            ),
        )


@dataclass(frozen=True)
class StatementHeader:
    """
    The parts of a statement that are its own, without the statements it holds.
    """

    statement: ast.stmt
    """
    The statement.
    """

    @property
    def parts(self) -> list[ast.AST]:
        """
        A compound statement's test, iterable, context managers or subject, nothing of a
        ``try`` or a definition, and a simple statement whole.
        """
        statement = self.statement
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

    @property
    def every_call(self) -> list[ast.Call]:
        """
        Every call in the header, of any function.
        """
        return [
            node
            for part in self.parts
            for node in ast.walk(part)
            if isinstance(node, ast.Call)
        ]

    @property
    def own_calls(self) -> list[SelfMethodCall]:
        """
        The calls of ``self``'s methods in the header, in the order they are made.
        """
        return SelfMethodCall.find_all(self.parts)
