"""
The ``basstler model-scale`` commands: showing and picking the scale a person's plan items
are recommended on.
"""

from __future__ import annotations

from pathlib import Path

from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.plan.model_scale import ModelScale, ModelScaleSetting
from basstler.plan.model_scale_store import ModelScaleStore
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""


class ModelScaleExitCode(ExitCode):
    """
    What a ``basstler model-scale`` command's exit status tells its caller.
    """

    SUCCESS = 0
    """
    The command did what it was asked.
    """


model_scale_app = App(
    name="model-scale",
    help="Show and pick the models your plan items are recommended on.",
)
"""
The ``model-scale`` command group.
"""


@model_scale_app.command(name="show")
def show_scale() -> ModelScaleExitCode:
    """
    Print the scale in force, with the model and effort it chooses for each difficulty.
    """
    logger.info(ModelScaleStore.from_project_root(Path.cwd()).read().scale.describe())
    return ModelScaleExitCode.SUCCESS


@model_scale_app.command(name="set")
def set_scale(scale: ModelScale) -> ModelScaleExitCode:
    """
    Pick the scale your plan items are recommended on, and push the notes branch.

    :param scale: The scale to pick: ``max`` on a Claude Max subscription.
    """
    ModelScaleStore.from_project_root(Path.cwd()).write(
        ModelScaleSetting(scale), f"Set the model scale to {scale}"
    )
    return ModelScaleExitCode.SUCCESS
