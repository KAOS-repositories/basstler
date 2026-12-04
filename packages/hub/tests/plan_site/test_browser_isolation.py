"""
Tests that a page the plan site is tested in reaches nothing on the network.
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page

from basstler.text_file import TextFile

from .test_build_site import MERGED_PULL_REQUEST

# %% requests no test answers

FETCH_IS_ANSWERED = Path(__file__).with_name("fetch_is_answered.js")
"""
A function of an address telling whether fetching it got an answer.
"""


def test_a_request_no_test_answers_is_refused(browser_page: Page):
    """
    An answer from the real GitHub would make a test depend on the network.
    """
    answered = browser_page.evaluate(
        TextFile(FETCH_IS_ANSWERED).read(), MERGED_PULL_REQUEST.api_url
    )

    assert answered is False
