"""
Tests that a flow file shows every step its run calls, in the order the run calls them,
whatever statement the run calls them from.
"""

from __future__ import annotations

import pkgutil

import pytest

from basstler.flows.exceptions import FlowSourceIncomplete
from basstler.flows.flow_parts import FlowPart
from basstler.flows.flow_file import (
    FlowFile,
    FlowFileBuilder,
    FlowFileCall,
    FlowFileChoice,
    FlowFileItem,
    SourceCatalog,
    StepSwitch,
)
from basstler.flows.skeleton import FlowSkeleton
from basstler.flows.source_definitions import SourceDefinitions
from basstler.flows.tracing import CallTracer, FlowTrace, ProjectCall
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import (
    ParcelExample,
    StandInExample,
    ToyShopExample,
)

# %% helpers

PARCELS_MODULE = "toy_shop.parcels."
"""
What opens the dotted name of every function the shipping flows define.
"""


def flow_file_of(
    example: ParcelExample | ToyShopExample | StandInExample,
) -> FlowFile:
    """
    :return: The flow file built from *example*, traced in this process.
    """
    trace = CallTracer(source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,)).trace(
        pkgutil.resolve_name(example)(), example
    )
    catalog = SourceCatalog()
    skeleton = FlowSkeleton.from_source(
        catalog.definitions_of(trace.run.path), trace.flow_class
    )
    return FlowFileBuilder(skeleton=skeleton, trace=trace, catalog=catalog).build()


def outline(items: tuple[FlowFileItem, ...] | None, indent: str = "") -> list[str]:
    """
    :return: *items* as lines: a step switch, a call with how often it repeats and the
        items below it, a choice with its branches, or an action.
    """
    lines: list[str] = []
    for item in items or ():
        if isinstance(item, StepSwitch):
            lines.append(f"{indent}step {item.step}")
        elif isinstance(item, FlowFileCall):
            repeated = f" ({item.loop})" if item.loop else ""
            lines.append(
                f"{indent}call {item.call.removeprefix(PARCELS_MODULE)}{repeated}"
            )
            lines.extend(outline(item.do, indent + "  "))
        elif isinstance(item, FlowFileChoice):
            lines.append(f"{indent}choose {item.choose}")
            for branch in item.branches:
                lines.append(f"{indent}  when {branch.when}")
                lines.extend(outline(branch.do, indent + "    "))
        else:
            lines.append(f"{indent}- {item}")
    return lines


# %% steps the run calls from inside other statements


def test_a_step_called_in_a_for_loop_shows_once_with_its_repeats(toy_shop_importable):
    """
    The step a ``for`` loop calls for each of two parcels shows once, made twice, and
    the step after the loop still shows.
    """
    flow_file = flow_file_of(ParcelExample.TWO_PARCELS_PACKED)

    assert outline(flow_file.entry.do) == [
        "step wrap-the-parcel",
        "call PackParcels.wrap_the_parcel (2 times)",
        "step seal-the-box",
        "call PackParcels.seal_the_box",
    ]


def test_a_step_called_while_a_condition_holds_shows_once_with_its_repeats(
    toy_shop_importable,
):
    """
    The condition a ``while`` loop tests shows once, and the step it repeats once with
    how often it ran.
    """
    flow_file = flow_file_of(ParcelExample.TWO_PARCELS_LOADED)

    assert outline(flow_file.entry.do) == [
        "call FillTheVan.parcels_are_waiting",
        "step load-a-parcel",
        "call FillTheVan.load_a_parcel (2 times)",
        "step close-the-van",
        "call FillTheVan.close_the_van",
    ]


def test_a_step_behind_a_plain_if_that_did_not_run_shows_as_a_branch(
    toy_shop_importable,
):
    """
    An ``if`` testing no condition becomes a choice worded by its test as written, the
    step it guards shown on the branch that did not run, and the step after it still
    shows.
    """
    flow_file = flow_file_of(ParcelExample.LIGHT_PARCEL_LABELLED)

    assert outline(flow_file.entry.do) == [
        "choose HEAVY_GRAMS < weight",
        "  when yes",
        "    step add-the-heavy-sticker",
        "    call LabelParcel.add_the_heavy_sticker",
        "  when otherwise",
        "step print-the-label",
        "call LabelParcel.print_the_label",
    ]


def test_a_step_called_on_what_another_returns_shows_after_it(toy_shop_importable):
    """
    In ``self.hand_over(self.weigh_the_parcel(parcel))`` the parcel is weighed first,
    and both steps show.
    """
    flow_file = flow_file_of(ParcelExample.PARCEL_SHIPPED)

    assert outline(flow_file.entry.do) == [
        "step weigh-the-parcel",
        "call ShipParcel.weigh_the_parcel",
        "step hand-over",
        "call ShipParcel.hand_over",
    ]


def test_a_condition_returning_more_than_a_truth_value_takes_the_branch_that_ran(
    toy_shop_importable,
):
    """
    A condition returning the damages it found, rather than a truth value, shows the
    branch that ran from the trace and the other from the source.
    """
    flow_file = flow_file_of(ParcelExample.DENTED_PARCEL_RETURNED)

    assert outline(flow_file.entry.do) == [
        "call ReturnParcel.damages_found",
        "choose the damages the parcel shows",
        "  when yes",
        "    step refund",
        "    call ReturnParcel.refund",
        "      - books the refund",
        "  when otherwise",
        "    step restock",
        "    call ReturnParcel.restock",
    ]


def test_an_action_on_a_line_that_never_ran_is_left_out(toy_shop_importable):
    """
    Of the refund's two actions, the refusal on the branch that never ran is left out.
    """
    flow_file = flow_file_of(ParcelExample.DENTED_PARCEL_RETURNED)

    refund = next(
        item
        for choice in flow_file.entry.do or ()
        if isinstance(choice, FlowFileChoice)
        for item in choice.branches[0].do or ()
        if isinstance(item, FlowFileCall)
    )
    assert refund.do == ("books the refund",)


def test_a_step_the_source_does_not_name_still_shows(toy_shop_importable):
    """
    A step the run calls through :func:`getattr` is not lost: it shows, under its step,
    after what the source names.
    """
    flow_file = flow_file_of(ParcelExample.BOX_SEALED_BY_NAME)

    assert outline(flow_file.entry.do) == [
        "step seal-the-box",
        "call SealByName.seal_the_box",
    ]


def test_a_negated_condition_labels_the_branch_it_guards_no(toy_shop_importable):
    """
    ``if not`` a condition labels the branch it guards *no*, which ran because the
    condition did not hold.
    """
    flow_file = flow_file_of(ParcelExample.UNSEALED_PARCEL_CHECKED)

    assert outline(flow_file.entry.do) == [
        "call CheckParcel.parcel_is_sealed",
        "choose whether the parcel is sealed",
        "  when no",
        "    step seal",
        "    call CheckParcel.seal",
        "  when otherwise",
        "step dispatch",
        "call CheckParcel.dispatch",
    ]


def test_an_elif_is_a_choice_inside_the_other_branch(toy_shop_importable):
    """
    The ``elif`` is a choice on the branch its ``if`` did not take, and the statement
    after the chain, reached only when every test failed, is the last branch.
    """
    flow_file = flow_file_of(ParcelExample.PARCEL_SORTED_FOR_POST)

    assert outline(flow_file.entry.do) == [
        "choose weight > 1000",
        "  when yes",
        "    step send-by-freight",
        "    call SortParcel.send_by_freight",
        "  when otherwise",
        "    choose weight > 100",
        "      when yes",
        "        step send-by-post",
        "        call SortParcel.send_by_post",
        "      when otherwise",
        "        step send-as-letter",
        "        call SortParcel.send_as_letter",
    ]


# %% what the flow declares


def test_the_trigger_and_tags_are_the_ones_the_flow_class_declares(
    toy_shop_importable,
):
    """
    The flow file's trigger and tags are the flow class's :attr:`Flow.trigger` and
    :attr:`Flow.tags`.
    """
    flow_file = flow_file_of(ToyShopExample.THREE_ARTICLES_BOUGHT)
    place_order = pkgutil.resolve_name("toy_shop.ordering:PlaceOrder")

    assert (flow_file.trigger, flow_file.tags) == (
        place_order.trigger,
        place_order.tags,
    )


# %% what a flow file needs


def test_a_flow_without_its_input_and_output_is_refused():
    """
    A flow whose run's docstring describes neither its input nor its output raises
    :class:`FlowSourceIncomplete` naming both.
    """
    definitions = SourceDefinitions(PythonSourceFile(FlowsSnippet.MISSHAPEN_FLOW))
    skeleton = FlowSkeleton.from_source(definitions, "WeighParcel")
    trace = FlowTrace(
        flow_class="WeighParcel",
        trigger=None,
        tags=(),
        run=ProjectCall(
            function="misshapen_flow.WeighParcel.run",
            path=FlowsSnippet.MISSHAPEN_FLOW,
            qualified_name="WeighParcel.run",
        ),
    )

    with pytest.raises(FlowSourceIncomplete) as refused:
        FlowFileBuilder(skeleton=skeleton, trace=trace).build()

    assert refused.value.missing == (FlowPart.INPUT, FlowPart.OUTPUT)


def test_a_mocked_function_gives_no_role(toy_shop_importable):
    """
    A function the example mocks is named as the calling line names it, so no module's
    docstring describes it.
    """
    flow_file = flow_file_of(StandInExample.APPLES_ANNOUNCED)

    announce_arrival = pkgutil.resolve_name("toy_shop.restocking:AnnounceArrival")
    assert flow_file.roles == {
        f"{announce_arrival.__module__}.{announce_arrival.__qualname__}": (
            "Announce an article's arrival"
        )
    }
