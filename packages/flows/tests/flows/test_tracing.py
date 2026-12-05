"""
Tests that a flow example's run is traced through the project's own code into a folded
call tree.
"""

from __future__ import annotations

import importlib.util
import pkgutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

from basstler.environment import InterpreterVariable
from basstler.flows.exceptions import (
    FlowRunNotTraced,
    FlowSourceIncomplete,
    NoMonitoringToolFree,
)
from basstler.flows.flow_parts import FlowPart
from basstler.flows.tracing import (
    MONITORING_TOOL_COUNT,
    RESERVED_MONITORING_TOOLS,
    TOOL_NAME,
    CallNamedByItsLine,
    CallRecord,
    CallRecorder,
    CallTracer,
    CodeOwner,
    FlowTracing,
    LineRecorder,
    ProjectCall,
    StandInCall,
    TracedCall,
)
from basstler.flows.source_definitions import SourceDefinitions
from basstler.python_source_file import PythonSourceFile
from basstler_testing.constants.paths import FlowsSnippet
from basstler_testing.flow_examples import (
    ParcelExample,
    StandInExample,
    ToyShopExample,
)

# %% reading a traced tree


def calls_with_their_source(call: TracedCall) -> tuple[object, ...]:
    """
    :return: *call* as its function, the source line it was called from, how often in
        a row, what it returned when a truth value, and the same for the calls below.
    """
    called_from = (
        None
        if call.caller_path is None or call.call_line is None
        else SourceDefinitions(PythonSourceFile(call.caller_path)).line(call.call_line)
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
    place_order = pkgutil.resolve_name("toy_shop.ordering:PlaceOrder")
    pricing = pkgutil.resolve_name("toy_shop.ordering:Pricing")
    mailbox = pkgutil.resolve_name("toy_shop.ordering:Mailbox")

    trace = tracer.trace(example, ToyShopExample.THREE_ARTICLES_BOUGHT)

    assert calls_with_their_source(trace.run) == (
        place_order.run.__qualname__,
        None,
        1,
        None,
        (
            (
                place_order.price_the_basket.__qualname__,
                "total = self.price_the_basket(basket)  # to know what the customer owes",
                1,
                None,
                (
                    (
                        pricing.total_of.__qualname__,
                        "return self.pricing.total_of(basket)",
                        1,
                        None,
                        (
                            (
                                pricing.price_of.__qualname__,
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
                place_order.basket_is_empty.__qualname__,
                "if self.basket_is_empty(basket):",
                1,
                False,
                (),
            ),
            (
                place_order.take_the_payment.__qualname__,
                "self.take_the_payment(total)",
                1,
                None,
                (),
            ),
            (
                place_order.send_the_receipt.__qualname__,
                "return self.send_the_receipt(total)",
                1,
                None,
                (
                    (
                        mailbox.send.__qualname__,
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

    assert tracing.trace() == tracing.trace()


def test_an_example_that_never_runs_its_flow_is_refused(toy_shop_importable):
    """
    An example whose run never calls its flow's run raises :class:`FlowRunNotTraced`.
    """
    tracer = CallTracer(source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,))
    example = pkgutil.resolve_name(ToyShopExample.BASKET_NEVER_PLACED)()

    with pytest.raises(FlowRunNotTraced):
        tracer.trace(example, ToyShopExample.BASKET_NEVER_PLACED)


def test_a_flow_taking_its_run_from_another_file_is_refused(toy_shop_importable):
    """
    A flow whose run is defined by the flow it extends, in another file, raises
    :class:`FlowSourceIncomplete` missing a run of its own.
    """
    tracer = CallTracer(source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,))
    example = pkgutil.resolve_name(ToyShopExample.APPLES_REORDERED_BY_EXPRESS)()

    with pytest.raises(FlowSourceIncomplete) as refused:
        tracer.trace(example, ToyShopExample.APPLES_REORDERED_BY_EXPRESS)

    assert refused.value.missing == (FlowPart.OWN_RUN,)


# %% recording code outside the source roots


@contextmanager
def guarded() -> Iterator[None]:
    """
    A generator outside the source roots, which an exception raised in its block is
    thrown into.
    """
    yield


def test_an_exception_thrown_into_code_outside_the_source_roots_reaches_the_caller(
    tmp_path: Path,
):
    """
    An exception thrown into a generator outside the source roots while recording
    reaches the caller as raised.
    """
    recorder = CallRecorder(source_roots=(tmp_path,))

    with recorder.monitoring(), pytest.raises(LookupError), guarded():
        raise LookupError


def test_monitoring_ends_when_the_recorded_block_raises(tmp_path: Path):
    """
    An exception leaving the recorded block frees the monitoring tool it used.
    """
    recorder = CallRecorder(source_roots=(tmp_path,))

    with pytest.raises(LookupError), recorder.monitoring():
        raise LookupError

    tools_in_use = [
        sys.monitoring.get_tool(tool) for tool in range(MONITORING_TOOL_COUNT)
    ]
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


def test_an_installed_library_inside_a_source_root_is_not_the_project_s():
    """
    With the environment's own directory as a source root, as a flat project holding its
    virtual environment has, a library installed in it is still no code of the project.
    """
    recorder = LineRecorder(source_roots=(Path(sys.prefix).resolve(),))

    assert recorder.owner_of(pytest.approx.__code__) is CodeOwner.OTHER


def scale_made_in_a_function() -> object:
    """
    A scale whose class is defined inside this function.
    """

    @dataclass
    class Scale:
        """
        Weighs parcels.
        """

        def heaviest_of(self, parcels: list[Parcel]) -> int:
            """
            :return: The heaviest parcel's weight.
            """
            return heaviest(parcels)

    return Scale()


def test_a_method_of_a_class_local_to_a_function_is_recorded_as_a_call():
    """
    A method of a class defined inside a function has a name of its own, so it is
    recorded as a call, unlike a function local to another.
    """
    scale = scale_made_in_a_function()
    parcels = [Parcel(weight=500)]
    recorder = CallRecorder(source_roots=(Path(__file__).parent,))

    with recorder.monitoring():
        scale.heaviest_of(parcels)

    assert [
        (call.code, [below.code for below in call.calls])
        for call in recorder.root.calls
    ] == [(type(scale).heaviest_of.__code__, [heaviest.__code__])]


def test_code_compiled_from_text_is_not_the_project_s_under_any_source_root(
    monkeypatch: pytest.MonkeyPatch,
):
    """
    With the working directory as a source root, the generated initializer calling the
    check still records no caller, since its ``<string>`` file is no file.
    """
    here = Path(__file__).parent
    monkeypatch.chdir(here)
    recorder = CallRecorder(source_roots=(here,))

    with recorder.monitoring():
        Parcel(weight=500)

    assert [(call.code, call.caller_path) for call in recorder.root.calls] == [
        (Parcel.__post_init__.__code__, None)
    ]


def test_a_class_body_run_by_an_import_is_not_recorded():
    """
    Importing a module of the project while recording runs its class's body, which is no
    call.
    """
    specification = importlib.util.spec_from_file_location(
        "lazily_imported", FlowsSnippet.LAZILY_IMPORTED
    )
    module = importlib.util.module_from_spec(specification)
    recorder = CallRecorder(source_roots=(FlowsSnippet.DIRECTORY,))

    with recorder.monitoring():
        specification.loader.exec_module(module)

    assert recorder.root.calls == []


# %% generators


def numbers() -> Iterator[int]:
    """
    :return: One, two and three, one at a time.
    """
    yield 1
    yield 2
    yield 3


def counted() -> int:
    """
    :return: The sum of :func:`numbers`, read to the end.
    """
    total = 0
    for number in numbers():
        total += number
    return total


def first_number() -> int:
    """
    :return: The first of :func:`numbers`, the rest never read.
    """
    for number in numbers():
        return number
    return 0


def calls_below(record: CallRecord) -> list[tuple[object, list[object]]]:
    """
    :return: The code of each call below *record*, with the code of the calls below it.
    """
    return [(call.code, [below.code for below in call.calls]) for call in record.calls]


def test_a_generator_read_to_the_end_is_one_call():
    """
    Resuming a generator for each of its values continues its one call.
    """
    recorder = CallRecorder(source_roots=(Path(__file__).parent,))

    with recorder.monitoring():
        counted()

    assert calls_below(recorder.root) == [(counted.__code__, [numbers.__code__])]


def test_closing_a_generator_left_unread_is_no_call():
    """
    The generator closed once its reader returns is not recorded as called again.
    """
    recorder = CallRecorder(source_roots=(Path(__file__).parent,))

    with recorder.monitoring():
        first_number()

    assert calls_below(recorder.root) == [(first_number.__code__, [numbers.__code__])]


# %% monitoring


def test_code_one_recorder_skipped_is_recorded_by_the_next(tmp_path: Path):
    """
    Code outside the first recorder's source roots, skipped by it, is recorded by a
    later recorder whose roots hold it.
    """
    parcel = Parcel(weight=500)
    skipping = CallRecorder(source_roots=(tmp_path,))
    with skipping.monitoring():
        weigh(parcel)
    recorder = CallRecorder(source_roots=(Path(__file__).parent,))

    with recorder.monitoring():
        weigh(parcel)

    assert [call.code for call in recorder.root.calls] == [weigh.__code__]


@pytest.fixture
def every_monitoring_tool_taken() -> Iterator[None]:
    """
    Every :mod:`sys.monitoring` tool taken by another, given back afterwards.
    """
    free = [
        tool
        for tool in range(MONITORING_TOOL_COUNT)
        if sys.monitoring.get_tool(tool) is None
    ]
    for tool in free:
        sys.monitoring.use_tool_id(tool, "another tool")
    yield
    for tool in free:
        sys.monitoring.free_tool_id(tool)


def test_monitoring_with_every_tool_taken_is_refused(
    every_monitoring_tool_taken, tmp_path: Path
):
    """
    With no monitoring tool free, recording raises :class:`NoMonitoringToolFree`.
    """
    recorder = CallRecorder(source_roots=(tmp_path,))

    with pytest.raises(NoMonitoringToolFree), recorder.monitoring():
        pass


def test_monitoring_leaves_the_tools_python_reserves_to_others(tmp_path: Path):
    """
    The recorder takes the first tool no debugger, coverage tool, profiler or optimizer
    has a claim on, so they can still start while it records.
    """
    recorder = LineRecorder(source_roots=(tmp_path,))
    unreserved = sorted(
        set(range(MONITORING_TOOL_COUNT)) - set(RESERVED_MONITORING_TOOLS)
    )

    with recorder.monitoring():
        taken = [
            tool
            for tool in range(MONITORING_TOOL_COUNT)
            if sys.monitoring.get_tool(tool) == TOOL_NAME
        ]

    assert taken == unreserved[:1]


# %% calls leaving the project's code


def boundaries_with_their_source(call: TracedCall) -> tuple[object, ...]:
    """
    :return: *call* as its function, the source line it was called from, whether it
        left the project's code, and the same for the calls below.
    """
    return (
        call.function,
        SourceDefinitions(PythonSourceFile(call.caller_path)).line(call.call_line)
        if call.caller_path is not None and call.call_line is not None
        else None,
        call.outside_the_project,
        tuple(boundaries_with_their_source(below) for below in call.calls),
    )


def test_a_call_into_a_stand_in_is_one_call_named_as_the_project_knows_it(
    toy_shop_importable,
):
    """
    An override written outside the source root shows as the toy shop method it
    overrides, a duck-typed fake and a mock as the calling line names them; none shows
    what runs below it.
    """
    tracer = CallTracer(source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,))
    example = pkgutil.resolve_name(StandInExample.TWELVE_APPLES_RESTOCKED)()
    restock = pkgutil.resolve_name("toy_shop.restocking:RestockShelf")
    supplier = pkgutil.resolve_name("toy_shop.restocking:Supplier")
    module = restock.__module__

    trace = tracer.trace(example, StandInExample.TWELVE_APPLES_RESTOCKED)

    assert boundaries_with_their_source(trace.run) == (
        f"{module}.{restock.run.__qualname__}",
        None,
        False,
        (
            (
                f"{module}.{restock.take_the_delivery.__qualname__}",
                "delivered = self.take_the_delivery(article)",
                False,
                (
                    (
                        f"{module}.{supplier.deliver.__qualname__}",
                        "delivered = self.supplier.deliver(article)  # to receive the "
                        "articles",
                        True,
                        (),
                    ),
                    (
                        "self.scale.weigh",
                        "self.scale.weigh(article)  # to check the weight",
                        True,
                        (),
                    ),
                ),
            ),
            (
                f"{module}.{restock.write_it_down.__qualname__}",
                "self.write_it_down(article, delivered)",
                False,
                (
                    (
                        "self.ledger.record",
                        "self.ledger.record(article, delivered)  # to keep the stock",
                        True,
                        (),
                    ),
                ),
            ),
        ),
    )


def shapes_of(call: TracedCall) -> tuple[object, ...]:
    """
    :return: The class of *call*, and the same for the calls below it.
    """
    return (type(call), tuple(shapes_of(below) for below in call.calls))


def test_each_call_keeps_its_shape_through_the_trace_file(
    monkeypatch: pytest.MonkeyPatch,
):
    """
    A call of the project's code, a stand-in shown as the method it overrides and a call
    named by its line are read back from the tracing process's file as recorded.
    """
    monkeypatch.setenv(
        InterpreterVariable.IMPORT_PATH, str(FlowsSnippet.TOY_SHOP_TESTS)
    )
    tracing = FlowTracing(
        example=StandInExample.TWELVE_APPLES_RESTOCKED,
        source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,),
    )

    trace = tracing.trace()

    assert shapes_of(trace.run) == (
        ProjectCall,
        (
            (ProjectCall, ((StandInCall, ()), (CallNamedByItsLine, ()))),
            (ProjectCall, ((CallNamedByItsLine, ()),)),
        ),
    )


# %% the tracing process


def test_an_example_printing_words_outside_ascii_is_traced(toy_shop_importable):
    """
    An example announcing its receipt in German, with a check mark, is traced in its own
    process.
    """
    tracing = FlowTracing(
        example=ParcelExample.RECEIPT_ANNOUNCED,
        source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,),
    )

    trace = tracing.trace()

    place_order = pkgutil.resolve_name("toy_shop.ordering:PlaceOrder")
    assert trace.flow_class == place_order.__qualname__


def test_an_example_printing_as_its_process_ends_is_traced(toy_shop_importable):
    """
    What the example's process prints after the trace is written leaves the trace whole.
    """
    tracing = FlowTracing(
        example=ParcelExample.CLOSING_ANNOUNCED,
        source_roots=(FlowsSnippet.TOY_SHOP_SOURCES,),
    )

    trace = tracing.trace()

    place_order = pkgutil.resolve_name("toy_shop.ordering:PlaceOrder")
    assert trace.flow_class == place_order.__qualname__
