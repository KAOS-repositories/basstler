"""
The classes and markers a project writes its use cases and flows in: plain Python that
runs as written, and whose shape a reader takes from the source without importing it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any

from basstler.class_property import classproperty

# %% markers


def step[Method: Callable[..., Any]](method: Method) -> Method:
    """
    Mark a flow's method as one of its steps: its name is the step's title and its
    docstring the step's text.

    :return: *method*, unchanged.
    """
    return method


def condition[Method: Callable[..., Any]](method: Method) -> Method:
    """
    Mark a flow's method as a named branch of its :meth:`Flow.run`: its docstring says
    what is decided.

    :return: *method*, unchanged.
    """
    return method


def targets[Test: Callable[..., Any]](
    *definitions: Callable[..., Any],
) -> Callable[[Test], Test]:
    """
    Mark a unit test as being for *definitions*, the steps or other definitions it
    tests, beside the others it merely runs.

    :return: A marker leaving the test unchanged.
    """
    return lambda test: test


# %% flows and use cases


class Flow(ABC):
    """
    One end-to-end flow from a user's input to its final output, whose docstring is its
    description and whose :meth:`run` calls only its steps and conditions.

    Clocks, randomness and input and output come in as constructor arguments, which a
    :class:`FlowExample` replaces with fakes.
    """

    @abstractmethod
    def run(self, *arguments: Any, **keyword_arguments: Any) -> Any:
        """
        Carry the flow out, calling only methods marked :func:`step` or
        :func:`condition`.

        :return: The flow's final output.
        """


class UseCase(ABC):
    """
    What one actor achieves with the project, whose docstring says what, realised by one
    or more flows.
    """

    @classproperty
    @abstractmethod
    def actor(cls) -> str:
        """
        Who achieves it, such as *consultant*.
        """

    @classproperty
    @abstractmethod
    def flows(cls) -> tuple[type[Flow], ...]:
        """
        The flows that realise it.
        """


# %% examples


class FlowExample[FlowType: Flow](ABC):
    """
    One run of a flow on committed inputs, its ports replaced by fakes: a test of the
    flow, and the run its call tree is traced from.
    """

    @abstractmethod
    def flow(self) -> FlowType:
        """
        :return: The flow, built with the example's fakes.
        """

    @abstractmethod
    def run(self, flow: FlowType) -> Any:
        """
        Run *flow* on the example's inputs.

        :return: What the flow's run returned.
        """
