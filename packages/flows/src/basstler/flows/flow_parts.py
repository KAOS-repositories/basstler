"""
The parts of a flow's source its flow file is read from.
"""

from __future__ import annotations

from enum import StrEnum

# %% the parts


class FlowPart(StrEnum):
    """
    The parts of a flow's source its file is read from, as a refusal names them.
    """

    CLASS = "its class, in the file named"
    """
    A class of the flow's name, subclassing :class:`~basstler.flows.construct.Flow`.
    """

    OWN_RUN = "a run of its own"
    """
    A :meth:`~basstler.flows.construct.Flow.run` the flow class defines itself, rather
    than taking from a flow it extends.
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
