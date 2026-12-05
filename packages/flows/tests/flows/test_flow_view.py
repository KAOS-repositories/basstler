"""
Tests that the calls a flow file shows below a step are each function the first time a
caller reaches it, with the calls leading to it.
"""

from __future__ import annotations

import pkgutil

import pytest

from basstler.flows.flow_file import (
    FlowFileBuilder,
    FlowFileCall,
    FlowFileChoice,
    FlowFileItem,
)
from basstler.flows.flow_view import CallSelection, FlowView, KeptCall
from basstler.flows.skeleton import FlowSkeleton
from basstler.flows.source_catalog import SourceCatalog
from basstler.flows.source_definitions import SourceDefinitions
from basstler.flows.tracing import CallTracer, ProjectCall
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import StandInExample, ToyShopExample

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


def step_items_in(
    view: FlowView, example: str = ToyShopExample.APPLES_REORDERED
) -> tuple[FlowFileItem, ...] | None:
    """
    :return: What the first step of the flow *example* runs shows in *view*.
    """
    trace = CallTracer(source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,)).trace(
        pkgutil.resolve_name(example)(), example
    )
    catalog = SourceCatalog()
    skeleton = FlowSkeleton.from_source(
        catalog.definitions_of(trace.run.path), trace.flow_class
    )
    flow_file = FlowFileBuilder(
        skeleton=skeleton, trace=trace, catalog=catalog, view=view
    ).build()
    step_call = next(
        item for item in flow_file.entry.do if isinstance(item, FlowFileCall)
    )
    return step_call.do


def view_outline(items: tuple[FlowFileItem, ...] | None, indent: str = "") -> list[str]:
    """
    :return: *items* as lines: a call with its reason and decision, a choice with
        whether it was reached, and each branch with whether it ran and what it would
        call.
    """
    lines: list[str] = []
    for item in items or ():
        if isinstance(item, FlowFileCall):
            reason = f" - {item.why}" if item.why else ""
            outside = " outside the project" if item.outside_the_project else ""
            lines.append(
                f"{indent}call {item.call.rpartition('.')[2]}{reason} "
                f"[{item.decision}]{outside}"
            )
            lines.extend(view_outline(item.do, indent + "  "))
        if isinstance(item, FlowFileChoice):
            reached = "" if item.reached else " (never reached)"
            lines.append(f"{indent}choose {item.choose}{reached}")
            for branch in item.branches:
                not_run = f" (not run, would call {list(branch.would_call)})"
                lines.append(
                    f"{indent}  when {branch.when}{'' if branch.ran else not_run}"
                )
                lines.extend(view_outline(branch.do, indent + "    "))
    return lines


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
    call = ProjectCall(
        function=f"toy_shop.stocktaking.{qualified_name}",
        path=FlowsSnippet.STOCKTAKING,
        qualified_name=qualified_name,
    )

    assert CallSelection(SourceCatalog()).is_trivial(call) is is_trivial


# %% what each view shows


def test_the_reasoned_view_shows_only_the_story_inside_the_decisions_commented_on(
    toy_shop_importable,
):
    """
    A call marked as a detail shows only the calls below it that are part of the story,
    in its place; an ``if`` without a comment shows only what ran inside it, and a
    commented one shows both branches, the one not run with what it would call, even
    where the example never reached it.
    """
    assert view_outline(step_items_in(FlowView.REASONED)) == [
        "call available - to see what is left [story]",
        "choose skips what the warehouse keeps for other shops (never reached)",
        "  when yes (not run, would call [])",
        "call reserve - to take what is there [story]",
        "  choose checks the warehouse holds enough",
        "    when yes",
        "      call shortfall - to tell what is missing [story]",
        "    when otherwise (not run, would call ['confirmed'])",
    ]


def test_the_details_view_shows_every_kept_call_and_every_decision(
    toy_shop_importable,
):
    """
    Details and calls nobody decided on show with their decision, and an ``if`` without
    a comment shows as a choice worded by its test.
    """
    assert view_outline(step_items_in(FlowView.DETAILS)) == [
        "call planned [detail]",
        "  call available - to see what is left [story]",
        "choose skips what the warehouse keeps for other shops (never reached)",
        "  when yes (not run, would call [])",
        "choose wanted == 0",
        "  when yes (not run, would call [])",
        "  when otherwise",
        "    call reserve - to take what is there [story]",
        "      call available [detail]",
        "      choose checks the warehouse holds enough",
        "        when yes",
        "          call shortfall - to tell what is missing [story]",
        "        when otherwise (not run, would call ['confirmed'])",
    ]


def test_a_call_outside_the_project_shows_alone(toy_shop_importable):
    """
    A call into a stand-in shows by the name the project knows it under, marked as
    outside the project and with nothing below it.
    """
    items = step_items_in(FlowView.DETAILS, StandInExample.TWELVE_APPLES_RESTOCKED)

    assert view_outline(items) == [
        "call deliver - to receive the articles [story] outside the project",
        "call weigh - to check the weight [story] outside the project",
    ]
