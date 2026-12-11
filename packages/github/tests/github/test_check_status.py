"""
Tests for basstler.github.pull_request_models.CheckStatus: which reported checks hold a
pull request back.
"""

from __future__ import annotations

import pytest

from basstler.github.pull_request_models import CheckResult, CheckStatus
from basstler.github.states import CheckOutcome

# %% checks holding a pull request back


@pytest.mark.parametrize(
    ("outcome", "holds_back"),
    [
        (CheckOutcome.SUCCESS, False),
        (CheckOutcome.NEUTRAL, False),
        (CheckOutcome.SKIPPED, False),
        (CheckOutcome.FAILURE, True),
        (CheckOutcome.ERROR, True),
        (CheckOutcome.CANCELLED, True),
        (CheckOutcome.TIMED_OUT, True),
        (CheckOutcome.ACTION_REQUIRED, True),
        (CheckOutcome.STALE, True),
        (CheckOutcome.STARTUP_FAILURE, True),
        (CheckOutcome.PENDING, True),
        (CheckOutcome.EXPECTED, True),
    ],
)
def test_a_check_holds_the_pull_request_back_unless_it_passed_or_was_set_aside(
    outcome: CheckOutcome, holds_back: bool
):
    """
    Only a passed, neutral or skipped check leaves the pull request free.
    """
    check = CheckResult(name="a check", outcome=outcome, target_url="")

    assert CheckStatus.over([check]).holding_back == ([check] if holds_back else [])
