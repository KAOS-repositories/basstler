"""
Tests that the calls a flow file shows below a step are each function the first time a
caller reaches it, with the calls leading to it.
"""

from __future__ import annotations

import pkgutil

import pytest

from basstler.flows.flow_view import CallSelection, KeptCall
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.source_definitions import SourceDefinitions
from basstler.flows.tracing import CallTracer, TracedCall
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import ToyShopExample

# %% helpers


def kept_with_their_source(kept: KeptCall) -> tuple[object, ...]:
    """
    :return: *kept* as its function, the source line it was called from, and the same
        for the calls kept below it.
    """
    call = kept.call
    return (
        call.qualified_name,
        SourceDefinitions(PythonSourceFile(call.caller_path)).line(call.call_line),
        tuple(kept_with_their_source(below) for below in kept.below),
    )


# %% which calls are kept


def test_a_function_shows_the_first_time_each_caller_reaches_it_in_a_step(
    toy_shop_importable,
):
    """
    A shelf counted again from the same step shows only when it reaches a function for
    the first time, counted from another function it shows again, and the shelf's size,
    kinds and sign never show.
    """
    tracer = CallTracer(source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,))
    example = pkgutil.resolve_name(ToyShopExample.PLUMS_LOOKED_FOR)()
    shelf = pkgutil.resolve_name("toy_shop.stocktaking:Shelf")
    step = tracer.trace(example, ToyShopExample.PLUMS_LOOKED_FOR).run.calls[0]

    kept = CallSelection(SourceCatalog()).kept_below(step)

    assert [kept_with_their_source(call) for call in kept] == [
        (shelf.count.__qualname__, 'apples = self.shelf.count("apple")', ()),
        (
            shelf.count.__qualname__,
            "looked_for = self.shelf.count(article)",
            ((shelf.missing.__qualname__, "return self.missing(article)", ()),),
        ),
        (
            shelf.total.__qualname__,
            "return apples + pears + looked_for + kinds + self.shelf.total()",
            (
                (
                    shelf.count.__qualname__,
                    "return sum(self.count(article) for article in self.articles)",
                    (),
                ),
            ),
        ),
    ]


@pytest.mark.parametrize(
    ("qualified_name", "is_trivial"),
    [
        pytest.param("Shelf.__len__", True, id="a dunder method"),
        pytest.param("Shelf.kinds", True, id="a property"),
        pytest.param("Shelf.sign", True, id="returning one attribute of self"),
        pytest.param("Shelf.missing", False, id="returning a constant"),
        pytest.param("Shelf.count", False, id="deciding"),
    ],
)
def test_a_function_is_trivial_when_it_only_reads_what_the_object_holds(
    qualified_name: str, is_trivial: bool
):
    """
    Dunder methods, properties and a body that only returns an attribute of ``self`` are
    trivial; anything else is not.
    """
    call = TracedCall(
        function=f"toy_shop.stocktaking.{qualified_name}",
        path=FlowsSnippet.STOCKTAKING,
        qualified_name=qualified_name,
    )

    assert CallSelection(SourceCatalog()).is_trivial(call) is is_trivial
