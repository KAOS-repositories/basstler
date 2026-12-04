"""
Fixtures of a headless browser the plan site's scripts are tested in.
"""

from __future__ import annotations

from collections.abc import Iterator
from enum import StrEnum
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Page, sync_playwright

# %% the network a page is kept from


class WebScheme(StrEnum):
    """
    The schemes of the addresses a page reaches over the network.
    """

    HTTP = "http"
    """
    Plain web addresses.
    """

    HTTPS = "https"
    """
    Encrypted web addresses.
    """

    @classmethod
    def is_scheme_of(cls, address: str) -> bool:
        """
        :param address: An address a page requests.
        :return: Whether it has one of these schemes, so requesting it reaches the
            network.
        """
        return urlsplit(address).scheme in tuple(cls)


# %% the browser

PAGE_TIMEOUT_MILLISECONDS = 90_000
"""
How long a page waits for a navigation, an element or an action before the test fails.
"""


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    """
    :return: A headless Chromium, shared by every test of the session.
    """
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def browser_page(browser: Browser) -> Iterator[Page]:
    """
    :param browser: The session's headless Chromium.
    :return: A fresh page in it, closed after the test, that refuses every web request
        no route the test adds answers.
    """
    page = browser.new_page()
    page.set_default_timeout(PAGE_TIMEOUT_MILLISECONDS)
    page.route(WebScheme.is_scheme_of, lambda route: route.abort())
    yield page
    page.close()
