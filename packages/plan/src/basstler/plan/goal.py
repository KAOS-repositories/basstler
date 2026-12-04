"""
A goal: an outcome named by the plan items that reach it, kept on the notes branch.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Annotated, Any

import pydantic
import yaml

from basstler.git.commands import GitCommandRunner
from basstler.json_model import ValidatedJSONModel
from basstler.locations import ProjectLocation
from basstler.personal_notes.branch import (
    NotesBranchWriter,
    NotesFileChanges,
    NotesWriteOutcome,
    PersonalNotesBranch,
    PersonalNotesLocation,
)
from basstler.plan.dependencies import DependencyReference
from basstler.plan.exceptions import UnknownGoalError
from basstler.shell_configuration import FetchedBranchReference
from basstler.text_file import TextFile

# %% the goal


def refuse_repeated(names: list[str], named_as: str) -> None:
    """
    :param names: Names that must each appear once.
    :param named_as: What the names are, for the error.
    :raises ValueError: If one appears more than once.
    """
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise ValueError(f"{named_as} are repeated: {', '.join(repeated)}")


def refuse_references_without_plan(references: list[str], named_as: str) -> None:
    """
    :param references: Item references as a goal file writes them.
    :param named_as: What the references are, for the error.
    :raises ValueError: If one is not ``<plan-id>/<item-id>`` or
        ``<owner>/<name>:<plan-id>/<item-id>``.
    """
    malformed = [
        text
        for text in references
        if not (reference := DependencyReference.from_text(text)).is_well_formed
        or not reference.names_another_plan
    ]
    if malformed:
        raise ValueError(
            f"{named_as} are each <plan-id>/<item-id> or "
            f"<owner>/<name>:<plan-id>/<item-id>; got {', '.join(malformed)}"
        )


def without_empty_fields(written: dict[str, Any]) -> dict[str, Any]:
    """
    :param written: A goal, or a part of one, as JSON.
    :return: The same, leaving out at every depth the fields that are empty or null.
    """
    return {
        key: (
            [without_empty_fields(entry) for entry in value]
            if isinstance(value, list) and value and isinstance(value[0], dict)
            else value
        )
        for key, value in written.items()
        if value not in (None, [], "")
    }


class GoalLane(ValidatedJSONModel):
    """
    A line of work within a goal that one person carries, side by side with the others.
    """

    identifier: Annotated[str, pydantic.Field(alias="id")]
    """
    The lane's short name, unique within its goal.
    """

    title: str
    """
    What the lane's work is about.
    """

    owner: str | None = None
    """
    The GitHub login of the person carrying the lane, or ``None`` while nobody does.
    """

    note: str | None = None
    """
    What the person carrying the lane should know about it.
    """


class GoalLink(ValidatedJSONModel):
    """
    A page that explains a goal, such as the research behind it.
    """

    title: str
    """
    What the page is, as its link reads.
    """

    url: pydantic.HttpUrl
    """
    Where the page is.
    """


class GoalMilestone(ValidatedJSONModel):
    """
    A named stage on the way to a goal, reached once every item it bundles is finished.
    """

    identifier: Annotated[str, pydantic.Field(alias="id")]
    """
    The milestone's short name, unique within its goal.
    """

    title: str
    """
    What is true once the milestone is reached.
    """

    items: list[str]
    """
    The items the milestone bundles, each written as a goal's targets are.
    """

    after: list[str] = pydantic.Field(default_factory=list)
    """
    The ids of the milestones it waits for on the goal's say, beyond those its items
    depend on through the plans.
    """

    lane: str | None = None
    """
    The id of the lane the milestone belongs to, or ``None`` for none.
    """

    note: str | None = None
    """
    What someone taking up the milestone should know, beyond its items' own notes.
    """

    @pydantic.field_validator("items")
    @classmethod
    def refuse_item_without_plan(cls, items: list[str]) -> list[str]:
        """
        :param items: The items as read.
        :raises ValueError: If one names no plan, or there are none.
        :return: The same items.
        """
        if not items:
            raise ValueError("a milestone bundles at least one item")
        refuse_references_without_plan(items, "a milestone's items")
        return items

    @property
    def item_references(self) -> list[DependencyReference]:
        """
        :attr:`items`, parsed.
        """
        return [DependencyReference.from_text(item) for item in self.items]


class Goal(ValidatedJSONModel):
    """
    An outcome and the items whose completion reaches it.

    Only the targets and milestones are stored; what they need is read from the plans.
    """

    identifier: Annotated[str, pydantic.Field(alias="id")]
    """
    The goal's short name, which is also its file's name.
    """

    title: str
    """
    The outcome, as a sentence that is true once the goal is reached.
    """

    description: str | None = None
    """
    Why the goal matters and how its work is shared out, in a few sentences.
    """

    links: list[GoalLink] = pydantic.Field(default_factory=list)
    """
    The pages that explain the goal, in the order shown.
    """

    targets: list[str] = pydantic.Field(default_factory=list)
    """
    The items that reach the outcome beyond those its milestones bundle, each as
    ``<plan-id>/<item-id>``, or as ``<owner>/<name>:<plan-id>/<item-id>`` for an item
    of another repository's notes.
    """

    milestones: list[GoalMilestone] = pydantic.Field(default_factory=list)
    """
    The stages the path is grouped into, in the order the goal lists them.
    """

    lanes: list[GoalLane] = pydantic.Field(default_factory=list)
    """
    The lines of work the milestones are shared out into, in the order shown.
    """

    @pydantic.field_validator("targets")
    @classmethod
    def refuse_target_without_plan(cls, targets: list[str]) -> list[str]:
        """
        :param targets: The targets as read.
        :raises ValueError: If one is not ``<plan-id>/<item-id>``.
        :return: The same targets.
        """
        refuse_references_without_plan(targets, "a goal's targets")
        return targets

    @pydantic.model_validator(mode="after")
    def refuse_goal_without_items(self) -> Goal:
        """
        :raises ValueError: If the goal names neither a target nor a milestone.
        :return: The same goal.
        """
        if not self.targets and not self.milestones:
            raise ValueError("a goal needs at least one target or milestone")
        return self

    @pydantic.model_validator(mode="after")
    def refuse_repeated_milestone(self) -> Goal:
        """
        :raises ValueError: If two milestones share an id.
        :return: The same goal.
        """
        refuse_repeated(
            [milestone.identifier for milestone in self.milestones], "milestone ids"
        )
        return self

    @pydantic.model_validator(mode="after")
    def refuse_unknown_wait(self) -> Goal:
        """
        :raises ValueError: If a milestone waits for itself or for no milestone of the
            goal.
        :return: The same goal.
        """
        identifiers = {milestone.identifier for milestone in self.milestones}
        unknown = sorted(
            {
                f"{milestone.identifier} after {awaited}"
                for milestone in self.milestones
                for awaited in milestone.after
                if awaited not in identifiers - {milestone.identifier}
            }
        )
        if unknown:
            raise ValueError(
                f"milestones wait for no other milestone of the goal: {', '.join(unknown)}"
            )
        return self

    @pydantic.model_validator(mode="after")
    def refuse_repeated_lane(self) -> Goal:
        """
        :raises ValueError: If two lanes share an id.
        :return: The same goal.
        """
        refuse_repeated([lane.identifier for lane in self.lanes], "lane ids")
        return self

    @pydantic.model_validator(mode="after")
    def refuse_unknown_lane(self) -> Goal:
        """
        :raises ValueError: If a milestone names a lane the goal does not list.
        :return: The same goal.
        """
        lanes = {lane.identifier for lane in self.lanes}
        unknown = sorted(
            {
                milestone.lane
                for milestone in self.milestones
                if milestone.lane is not None and milestone.lane not in lanes
            }
        )
        if unknown:
            raise ValueError(f"milestones name unknown lanes: {', '.join(unknown)}")
        return self

    @pydantic.model_validator(mode="after")
    def refuse_item_in_two_milestones(self) -> Goal:
        """
        :raises ValueError: If one item is bundled by two milestones.
        :return: The same goal.
        """
        refuse_repeated(
            [item for milestone in self.milestones for item in milestone.items],
            "items bundled by more than one milestone",
        )
        return self

    @classmethod
    def from_yaml(cls, text: str) -> Goal:
        """
        :param text: A goal file's YAML.
        :raises pydantic.ValidationError: If the YAML does not hold a valid goal.
        :return: The goal it holds.
        """
        return cls.from_json(yaml.safe_load(text) or {})

    @staticmethod
    def files_in(plans_directory: Path) -> list[Path]:
        """
        :param plans_directory: A checked-out plans directory.
        :return: The goal files under its goals directory, in file-name order.
        """
        return sorted(
            (plans_directory / ProjectLocation.PLAN_GOALS.name).glob("*.yaml")
        )

    @classmethod
    def every_goal_in(cls, plans_directory: Path) -> list[Goal]:
        """
        :param plans_directory: A checked-out plans directory.
        :raises pydantic.ValidationError: If a goal file does not hold a valid goal.
        :return: The goals under its goals directory, in file-name order.
        """
        return [
            cls.from_yaml(TextFile(path).read())
            for path in cls.files_in(plans_directory)
        ]

    @property
    def target_references(self) -> list[DependencyReference]:
        """
        :attr:`targets` and every milestone's items, parsed, each once.
        """
        texts = self.targets + [
            item for milestone in self.milestones for item in milestone.items
        ]
        return [DependencyReference.from_text(text) for text in dict.fromkeys(texts)]

    def render(self) -> str:
        """
        :return: The goal file's YAML, leaving out the fields left empty.
        """
        return yaml.safe_dump(
            without_empty_fields(self.to_json()),
            sort_keys=False,
            allow_unicode=True,
            width=92,
        )


# %% goals on the notes branch


@dataclass(frozen=True)
class GoalStore:
    """
    Reads and writes one repository's goals on its notes branch.
    """

    branch: PersonalNotesBranch
    """
    The notes branch holding the goals.
    """

    @classmethod
    def from_project_root(cls, project_root: Path) -> GoalStore:
        """
        :param project_root: The clone whose settings say where the notes are.
        :return: The store over that clone's notes branch.
        """
        return cls(
            PersonalNotesBranch(
                location=PersonalNotesLocation.resolve(project_root, os.environ),
                git=GitCommandRunner(project_root),
            )
        )

    @staticmethod
    def goal_path(identifier: str) -> PurePosixPath:
        """
        :param identifier: A goal's id.
        :return: That goal's file, relative to the notes branch's root.
        """
        return PurePosixPath(ProjectLocation.PLAN_GOALS) / f"{identifier}.yaml"

    def fetched_identifiers(self) -> tuple[str, ...]:
        """
        :return: The ids of the goals on the notes branch as last fetched, sorted.
        """
        listing = self.branch.git.attempt(
            "ls-tree",
            "--name-only",
            FetchedBranchReference.PERSONAL_NOTES.file_at(
                PurePosixPath(ProjectLocation.PLAN_GOALS)
            )
            + "/",
        )
        if not listing.succeeded:
            return ()
        return tuple(
            sorted(PurePosixPath(name).stem for name in listing.output.splitlines())
        )

    def read(self, identifier: str) -> Goal:
        """
        Fetch the notes branch, then read one goal.

        :param identifier: The goal's id.
        :raises NotesBranchMissingError: If no remote has the notes branch.
        :raises UnknownGoalError: If the notes branch holds no such goal.
        :return: The goal.
        """
        self.branch.fetch()
        known = self.fetched_identifiers()
        if identifier not in known:
            raise UnknownGoalError(identifier, known)
        return self.fetched_goal(identifier)

    def fetched_goal(self, identifier: str) -> Goal:
        """
        :param identifier: The id of a goal the notes branch held when last fetched.
        :return: That goal.
        """
        return Goal.from_yaml(
            self.branch.git.run(
                "show",
                FetchedBranchReference.PERSONAL_NOTES.file_at(
                    self.goal_path(identifier)
                ),
            )
        )

    def write(self, goal: Goal) -> NotesWriteOutcome:
        """
        Put the goal on the notes branch, in place of any with its id, and push it.

        :param goal: The goal the branch is to hold.
        :return: Whether anything was pushed.
        """
        return NotesBranchWriter(self.branch).write(
            NotesFileChanges({self.goal_path(goal.identifier): goal.render()}),
            f"Set goal {goal.identifier}",
        )
