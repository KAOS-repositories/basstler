"""
Which traced calls a flow file shows below a step, and how much of them each view
shows.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from enum import StrEnum

from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.tracing import TracedCall

DUNDER = "__"
"""
What opens and closes the name of a method Python calls by itself, such as
``__len__``.
"""

SELF = "self"
"""
The name a method's first parameter gives the object it runs on.
"""


class FlowView(StrEnum):
    """
    How much of the calls below the steps a flow file shows.
    """

    REASONED = "reasoned"
    """
    Only the calls whose caller says why it makes them, and the decisions commented on;
    the calls below a call left out show in its place.
    """

    DETAILS = "details"
    """
    Every call kept, and every decision.
    """


class PropertyDecorator(StrEnum):
    """
    The decorators that make a method read like an attribute.
    """

    PROPERTY = "property"
    """
    :class:`property`.
    """

    CACHED_PROPERTY = "cached_property"
    """
    :func:`functools.cached_property`.
    """

    CLASS_PROPERTY = "classproperty"
    """
    :class:`basstler.class_property.classproperty`.
    """


# %% the calls kept


@dataclass(frozen=True)
class KeptCall:
    """
    A traced call a flow file shows, with the calls kept below it.
    """

    call: TracedCall
    """
    The call.
    """

    below: tuple[KeptCall, ...] = ()
    """
    The calls kept below it, in order.
    """


@dataclass
class CallSelection:
    """
    Keeps, below a step, each function that is not trivial the first time each caller
    reaches it, together with the calls leading to it.
    """

    catalog: SourceCatalog
    """
    The sources the functions are read from.
    """

    seen: set[tuple[str, str]] = field(default_factory=set)
    """
    Each function reached so far in the step, with the function that called it.
    """

    def kept_below(self, call: TracedCall) -> tuple[KeptCall, ...]:
        """
        :return: The calls kept below *call*, in order.
        """
        kept: list[KeptCall] = []
        for below in call.calls:
            kept_further = self.kept_below(below)
            reached = (below.function, call.function)
            is_new = reached not in self.seen and not self.is_trivial(below)
            self.seen.add(reached)
            if is_new or kept_further:
                kept.append(KeptCall(call=below, below=kept_further))
        return tuple(kept)

    def is_trivial(self, call: TracedCall) -> bool:
        """
        :return: Whether the function of *call* only reads what its object holds: a
            dunder method, a property, or a body returning one attribute of ``self``;
            a function with no source is trivial unless it lies outside the project.
        """
        definition = self.catalog.definitions_of(call.path).by_qualified_name.get(
            call.qualified_name
        )
        if not isinstance(definition, ast.FunctionDef | ast.AsyncFunctionDef):
            return not call.outside_the_project
        if definition.name.startswith(DUNDER) and definition.name.endswith(DUNDER):
            return True
        if any(
            self.decorator_name(decorator) in PropertyDecorator
            for decorator in definition.decorator_list
        ):
            return True
        body = [
            statement
            for statement in definition.body
            if not (
                isinstance(statement, ast.Expr)
                and isinstance(statement.value, ast.Constant)
            )
        ]
        return (
            len(body) == 1
            and isinstance(body[0], ast.Return)
            and isinstance(body[0].value, ast.Attribute)
            and isinstance(body[0].value.value, ast.Name)
            and body[0].value.value.id == SELF
        )

    @staticmethod
    def decorator_name(decorator: ast.expr) -> str:
        """
        :return: The last part of the name *decorator* is written with, without its
            arguments.
        """
        if isinstance(decorator, ast.Call):
            decorator = decorator.func
        if isinstance(decorator, ast.Attribute):
            return decorator.attr
        if isinstance(decorator, ast.Name):
            return decorator.id
        return ""
