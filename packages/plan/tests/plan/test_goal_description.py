"""
Tests for what a goal says about itself: its description, its links and its milestones'
notes.
"""

from __future__ import annotations

import pydantic
import pytest

from basstler.plan.dependencies import PlanDirectory
from basstler.plan.goal import Goal
from basstler.plan.goal_path import GoalPath
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.plan.goal_path_fixtures import (
    GOAL_DESCRIPTION,
    GOAL_LINK,
    MILESTONE_NOTE,
    described_milestone_goal,
    recorded_pull_requests,
)

# %% the printed path


def described_path() -> GoalPath:
    """
    :return: The described goal's path, every pull request a draft.
    """
    return GoalPath.compute(
        described_milestone_goal(),
        PlanDirectory(DatasetLocation.GOAL_PLANS),
        recorded_pull_requests(draft=True),
    )


class TestTheDescribedPath:
    """
    The printed path and its report carry what the goal says about itself.
    """

    def test_the_printed_path_opens_with_the_description(self):
        """
        The description follows the goal's title line.
        """
        assert described_path().render().splitlines()[1] == GOAL_DESCRIPTION

    def test_the_printed_path_lists_the_links(self):
        """
        Each link has its line, with its title and address.
        """
        printed = described_path().render().splitlines()

        assert f"See: {GOAL_LINK['title']} - {GOAL_LINK['url']}" in printed

    def test_a_milestones_note_is_reported(self):
        """
        The first milestone's report carries its note.
        """
        assert described_path().report().milestones[0].milestone.note == MILESTONE_NOTE


# %% the goal file


class TestTheDescriptionInTheGoalFile:
    """
    A goal file's description, links and notes are read, checked and written back.
    """

    def test_they_are_written_back(self):
        """
        Writing the goal and reading it again gives the same goal.
        """
        goal = described_milestone_goal()

        assert Goal.from_yaml(goal.render()) == goal

    def test_a_link_without_an_address_is_refused(self):
        """
        A link's address is a web address.
        """
        written = described_milestone_goal().to_json()
        written["links"] = [{"title": "Nowhere", "url": "not an address"}]

        with pytest.raises(pydantic.ValidationError):
            Goal.from_json(written)

    def test_a_goal_without_a_description_is_written_without_one(self):
        """
        An unset description stays out of the file.
        """
        assert (
            "description"
            not in Goal(
                identifier="plain", title="Plain", targets=["plan/item"]
            ).render()
        )
