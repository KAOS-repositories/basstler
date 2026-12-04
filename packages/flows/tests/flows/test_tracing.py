"""
Tests that a flow example's run is traced through the project's own code into a folded
call tree.
"""

from __future__ import annotations

import pkgutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

from basstler.flows.exceptions import FlowRunNotTraced
from basstler.flows.tracing import (
    TOOL_NAME,
    CallRecorder,
    CallTracer,
    FlowTracing,
    TracedCall,
)
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import ToyShopExample

# %% reading a traced tree


def calls_with_their_source(call: TracedCall) -> tuple[object, ...]:
    """
    :return: *call* as its function, the source line it was called from, how often in
        a row, what it returned when a truth value, and the same for the calls below.
    """
    called_from = (
        None
        if call.caller_path is None or call.call_line is None
        else PythonSourceFile(call.caller_path)
        .read()
        .splitlines()[call.call_line - 1]
        .strip()
    )
    return (
        call.qualified_name,
        called_from,
        call.count,
        call.returned_truth,
        tuple(calls_with_their_source(below) for below in call.calls),
    )


# %% tracing


def test_the_trace_holds_the_project_calls_below_the_run_folded_where_they_repeat(
    toy_shop_importable,
):
    """
    Each call into the toy shop's code below the flow's run is kept with the line it was
    made on; the price of each of the three articles is one call made three times, and
    the condition keeps what it returned.
    """
    tracer = CallTracer(source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,))
    example = pkgutil.resolve_name(ToyShopExample.THREE_ARTICLES_BOUGHT)()

    trace = tracer.trace(example, ToyShopExample.THREE_ARTICLES_BOUGHT)

    assert trace.flow_class == "PlaceOrder"
    assert calls_with_their_source(trace.run) == (
        "PlaceOrder.run",
        None,
        1,
        None,
        (
            (
                "PlaceOrder.price_the_basket",
                "total = self.price_the_basket(basket)  # to know what the customer owes",
                1,
                None,
                (
                    (
                        "Pricing.total_of",
                        "return self.pricing.total_of(basket)",
                        1,
                        None,
                        (
                            (
                                "Pricing.price_of",
                                "total += self.price_of(article)  # to add the article's price",
                                3,
                                None,
                                (),
                            ),
                        ),
                    ),
                ),
            ),
            (
                "PlaceOrder.basket_is_empty",
                "if self.basket_is_empty(basket):",
                1,
                False,
                (),
            ),
            (
                "PlaceOrder.take_the_payment",
                "self.take_the_payment(total)",
                1,
                None,
                (),
            ),
            (
                "PlaceOrder.send_the_receipt",
                "return self.send_the_receipt(total)",
                1,
                None,
                (
                    (
                        "Mailbox.send",
                        "self.mailbox.send(receipt)  # to hand the receipt to the customer",
                        1,
                        None,
                        (),
                    ),
                ),
            ),
        ),
    )


def test_tracing_twice_gives_the_same_trace():
    """
    Two tracing processes of one example record the same tree.
    """
    tracing = FlowTracing(
        example=ToyShopExample.THREE_ARTICLES_BOUGHT,
        source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,),
    )

    assert tracing.traced() == tracing.traced()


def test_an_example_that_never_runs_its_flow_is_refused(toy_shop_importable):
    """
    An example whose run never calls its flow's run raises :class:`FlowRunNotTraced`.
    """
    tracer = CallTracer(source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,))
    example = pkgutil.resolve_name(ToyShopExample.BASKET_NEVER_PLACED)()

    with pytest.raises(FlowRunNotTraced):
        tracer.trace(example, ToyShopExample.BASKET_NEVER_PLACED)


# %% recording code outside the source roots


@contextmanager
def guarded() -> Iterator[None]:
    """
    A generator outside the source roots, which an exception raised in its block is
    thrown into.
    """
    yield


def test_an_exception_thrown_into_code_outside_the_source_roots_is_not_recorded(
    tmp_path: Path,
):
    """
    The exception reaches the caller as raised, and nothing outside the source roots is
    recorded.
    """
    recorder = CallRecorder(source_roots=(tmp_path,))

    with recorder.monitoring(), pytest.raises(LookupError), guarded():
        raise LookupError

    assert recorder.root.calls == []


def test_monitoring_ends_when_the_recorded_block_raises(tmp_path: Path):
    """
    An exception leaving the recorded block frees the monitoring tool it used.
    """
    recorder = CallRecorder(source_roots=(tmp_path,))

    with pytest.raises(LookupError), recorder.monitoring():
        raise LookupError

    tools_in_use = [sys.monitoring.get_tool(tool) for tool in range(6)]
    assert TOOL_NAME not in tools_in_use


@dataclass
class Parcel:
    """
    A dataclass whose generated initializer, code outside every file, calls its own
    check.
    """

    weight: int
    """
    The parcel's weight in grams.
    """

    def __post_init__(self) -> None:
        """
        Accept any weight.
        """


def test_a_call_made_from_code_outside_the_source_roots_has_no_caller():
    """
    The check the generated initializer calls is recorded without the file and line it
    was called from, since no reason can be read there.
    """
    recorder = CallRecorder(source_roots=(Path(__file__).parent,))

    with recorder.monitoring():
        Parcel(weight=500)

    assert [
        (call.code, call.caller_path, call.call_line) for call in recorder.root.calls
    ] == [(Parcel.__post_init__.__code__, None, None)]


def weigh(parcel: Parcel) -> int:
    """
    :return: The weight of *parcel*.
    """
    return parcel.weight


def heaviest(parcels: list[Parcel]) -> int:
    """
    :return: The weight of the heaviest of *parcels*, weighed by a function local to it.
    """

    def weighed(parcel: Parcel) -> int:
        """
        :return: The weight of *parcel*.
        """
        return weigh(parcel)

    return max(weighed(parcel) for parcel in parcels)


def test_a_function_local_to_another_is_recorded_as_part_of_it():
    """
    The calls a local function makes are recorded below the function it is local to.
    """
    parcels = [Parcel(weight=500)]
    recorder = CallRecorder(source_roots=(Path(__file__).parent,))

    with recorder.monitoring():
        heaviest(parcels)

    assert [
        (call.code, [below.code for below in call.calls])
        for call in recorder.root.calls
    ] == [(heaviest.__code__, [weigh.__code__])]
