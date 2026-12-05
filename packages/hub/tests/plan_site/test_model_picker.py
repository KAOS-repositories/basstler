"""
Tests for the plan page's model picker in the browser: the model and effort the action
button tells its reader to run, and how picking another scale's choice changes it.
"""

from __future__ import annotations

from http import HTTPStatus
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect

from basstler.locations import ProjectLocation
from basstler.plan.model_scale import ModelChoice, ModelScale, ModelScaleSetting
from basstler.plan_site.__main__ import RepositorySite

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.pull_request_api import api_pull_request
from basstler_testing.plan.first_plan import OPEN_PULL_REQUEST
from .test_handover_button import CLIPBOARD_RECORDER
from .test_live_states import (
    OPEN_ITEM,
    answers_with,
    open_first_plan_page,
    open_item_card,
)

# %% the owner's scale

OWNER_SCALE = ModelScaleSetting.from_file(
    DatasetLocation.SITE_PLANS.value / ProjectLocation.MODEL_SCALE.name
).scale
"""
The scale the owner of the dataset's notes picked.
"""


def copied_notice(choice: ModelChoice) -> str:
    """
    :param choice: The model and effort the picker holds.
    :return: What the action button reads once its command is copied.
    """
    return f"Copied - run /model {choice.model} and /effort {choice.effort} first"


@pytest.fixture
def open_item_actions(
    site: RepositorySite, browser_page: Page, tmp_path: Path
) -> Locator:
    """
    :return: The open item's model picker and action button, on the built first plan's
        page.
    """
    site.build(tmp_path)
    browser_page.add_init_script(path=CLIPBOARD_RECORDER)
    open_first_plan_page(
        browser_page,
        tmp_path,
        answers_with((HTTPStatus.OK, api_pull_request(OPEN_PULL_REQUEST))),
    )
    return open_item_card(browser_page).locator(".action-group")


# %% the notice beside the copied command


def test_the_copied_notice_names_the_model_and_effort_of_the_owners_scale(
    open_item_actions: Locator,
):
    """
    The site is built with the scale its notes' owner picked, not the default one.
    """
    button = open_item_actions.locator(".action-button")

    button.click()

    expect(button).to_have_text(
        copied_notice(OWNER_SCALE.choices[OPEN_ITEM.difficulty])
    )


@pytest.mark.parametrize("scale", list(ModelScale))
def test_picking_a_scales_choice_names_its_model_and_effort_instead(
    open_item_actions: Locator, scale: ModelScale
):
    """
    A reader on another subscription picks their scale's choice before copying.
    """
    choice = scale.choices[OPEN_ITEM.difficulty]
    open_item_actions.locator(".model-picker-toggle").click()
    open_item_actions.get_by_role("option", name=scale.label).click()
    button = open_item_actions.locator(".action-button")

    button.click()

    expect(open_item_actions.locator(".model-picker-toggle")).to_have_text(
        f"{choice.label} ▾"
    )
    expect(button).to_have_text(copied_notice(choice))
