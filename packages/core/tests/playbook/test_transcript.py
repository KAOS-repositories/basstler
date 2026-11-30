"""
Tests for :mod:`basstler.playbook.transcript`: which skills a session's transcript shows
it ran.
"""

from __future__ import annotations

from pathlib import Path

from basstler.playbook.built_in_skill import CodeReviewInvocation
from basstler.playbook.transcript import SessionTranscript

from basstler_testing.constants.paths import DatasetLocation

# %% the skills a session ran

REVIEW = CodeReviewInvocation(143)
"""
The review the recorded transcripts run or leave out.
"""


def test_a_transcript_shows_the_review_its_session_ran():
    """
    The review's skill call, with its arguments, is found among the session's tools.
    """
    assert SessionTranscript(DatasetLocation.TRANSCRIPT_REVIEW_RUN.value).ran(REVIEW)


def test_a_review_of_another_pull_request_is_not_this_one():
    """
    Skills run with other arguments, or other skills, do not count.
    """
    transcript = SessionTranscript(DatasetLocation.TRANSCRIPT_REVIEW_NOT_RUN.value)

    assert not transcript.ran(REVIEW)


def test_a_missing_transcript_shows_nothing_ran(tmp_path: Path):
    """
    Without a transcript, no skill counts as run.
    """
    assert not SessionTranscript(tmp_path / "missing.jsonl").ran(REVIEW)
