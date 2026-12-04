"""
The ordered path to a goal: its targets and everything they depend on across plans, with
what each step waits for and the action that carries it out.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from graphlib import TopologicalSorter

import pydantic

from basstler.github.pull_request_source import PullRequestSource
from basstler.github.pull_request_state import LiveState
from basstler.github.repository import PullRequestReference, Repository
from basstler.github.states import CombinedCheckState
from basstler.json_model import ValidatedJSONModel
from basstler.plan.dependencies import (
    DependencyReference,
    PlanDirectory,
    ResolvedDependency,
)
from basstler.plan.exceptions import MilestoneCycleError, UnresolvedGoalReferenceError
from basstler.plan.goal import Goal, GoalLane, GoalMilestone
from basstler.plan.item_action import ItemAction
from basstler.plan.model import DependencyRelease, ItemStatus
from basstler.plan.model_alias import ModelAlias
from basstler.plan.structure import Item

OWNER_PREFIX = "you: "
"""
What precedes a move in a printed path when the owner, not a session, makes it.
"""

# %% the commands


class GoalCommandName(StrEnum):
    """
    The ``basstler goal`` commands, each by the word that invokes it.
    """

    GROUP = "goal"
    """
    The command group every other member belongs to.
    """

    SET = "set"
    """
    Saves a goal.
    """

    SAVE = "save"
    """
    Saves the goal a file holds.
    """

    PATH = "path"
    """
    Prints a goal's whole path.
    """

    NEXT = "next"
    """
    Prints the command of the first step that can be acted on.
    """

    SUMMARY = "summary"
    """
    Prints one line per goal: how far it is and what comes next.
    """

    CHECK = "check"
    """
    Runs the done checks of a goal's steps and records the steps that pass as done.
    """

    MARK_DONE = "mark-done"
    """
    Records one step as done on its owner's word.
    """

    PUSHES_DONE = "pushes-done"
    """
    Records the commit a step's pull request takes no more pushes after.
    """

    def invocation(self, *arguments: str) -> str:
        """
        :param arguments: What follows the command's name.
        :return: The whole command as a person types it.
        """
        return " ".join(("basstler", GoalCommandName.GROUP, self, *arguments))


# %% the report


class PathStepReport(ValidatedJSONModel):
    """
    One unfinished step of a path, as a command prints it.
    """

    position: int
    """
    The step's place in the recommended sequence, counted from one.
    """

    reference: str
    """
    The step's item, as ``<plan-id>/<item-id>``.
    """

    next_move: str | None
    """
    What moves the step forward now: a session's command, or the owner's move after
    :data:`OWNER_PREFIX`; ``None`` while it waits.
    """

    title: str
    """
    The item's title.
    """

    status: ItemStatus
    """
    The status the item's plan records.
    """

    live_state: str
    """
    The item's pull request state on GitHub, as the plan site labels it.
    """

    pull_request_number: int | None
    """
    The item's pull request, if it has one.
    """

    check_state: CombinedCheckState | None
    """
    The verdict over the pull request's checks, or ``None`` when none was read.
    """

    recommended_model: ModelAlias | None
    """
    The model suited to the item, if one was recommended.
    """

    command: str | None
    """
    The command a session works on the step with, or ``None`` while it waits.
    """

    blockers: list[str]
    """
    What the item's plan records as blocking it.
    """

    awaited_merges: list[str]
    """
    The items the step cannot start before the merge of, each as ``<plan-id>/<item-id>``.
    """

    awaited_pushes: list[str]
    """
    The items the step cannot start before the pushes of are done, each as
    ``<plan-id>/<item-id>``.
    """

    owner_move: str | None
    """
    What the item's pull request waits on the owner for, or ``None`` when nothing.
    """

    owner_commands: list[str]
    """
    The commands the owner runs to make that move, in order.
    """

    closing_command: str | None
    """
    The command that records the step as done once it is carried out, or ``None`` for a
    step its pull request's merge finishes.
    """

    releases: list[str]
    """
    The steps that wait for this one, each as ``<plan-id>/<item-id>``.
    """


class PathGroupReport(ValidatedJSONModel):
    """
    The steps of a path that wait for the same items.
    """

    awaited: list[str]
    """
    The items the steps wait for, each as ``<plan-id>/<item-id>``; none for the steps
    that can be acted on now.
    """

    steps: list[PathStepReport]
    """
    The steps, in dependency order.
    """


class MilestoneReport(ValidatedJSONModel):
    """
    One milestone of a path, as a command prints it.
    """

    milestone: GoalMilestone
    """
    The milestone as the goal writes it.
    """

    state: MilestoneState
    """
    How far the milestone is.
    """

    wave: int
    """
    How many milestones deep it waits, counted from one for those that wait for none.
    """

    finished_items: list[str]
    """
    The entries of the milestone's items that are finished.
    """

    supporting_items: list[str]
    """
    The items no milestone bundles that it is the first to need, as the path names
    them.
    """

    awaits: list[str]
    """
    The milestones whose items its items depend on, by id.
    """

    awaits_on_goal: list[str]
    """
    The milestones it waits for only because the goal says so, by id.
    """

    repositories: list[str]
    """
    The repositories its items' pull requests live in, as ``owner/name``.
    """


class LaneReport(ValidatedJSONModel):
    """
    One lane of a goal, as a command prints it.
    """

    lane: GoalLane
    """
    The lane as the goal writes it.
    """

    milestones: list[str]
    """
    The ids of its milestones, in goal order.
    """

    done_milestones: list[str]
    """
    The entries of :attr:`milestones` that are done.
    """

    ready_milestones: list[str]
    """
    The entries of :attr:`milestones` that can be started now.
    """


class GoalPathReport(ValidatedJSONModel):
    """
    A goal's whole path, as a command prints it.
    """

    goal: Goal
    """
    The goal the path leads to.
    """

    next_move: str | None
    """
    What moves the first step that can be acted on, or ``None`` when none can.
    """

    groups: list[PathGroupReport]
    """
    The unfinished steps, the group that waits for nothing first.
    """

    finished: list[str]
    """
    The finished steps' items, each as ``<plan-id>/<item-id>``.
    """

    milestones: list[MilestoneReport] = pydantic.Field(default_factory=list)
    """
    The goal's milestones, in the order the goal lists them.
    """

    lanes: list[LaneReport] = pydantic.Field(default_factory=list)
    """
    The goal's lanes, in the order the goal lists them.
    """


# %% the owner's moves


class OwnerSituation(StrEnum):
    """
    What a step's pull request waits on the owner for; each value is the move, written
    around the pull request's number.
    """

    DRAFT_AWAITING_REVIEW = "review #{number} and mark it ready for review"
    """
    The pull request is a draft: only the owner moves it out of draft.
    """

    READY_TO_MERGE = "merge #{number}"
    """
    The pull request is out of draft: only the owner merges it.
    """


@dataclass(frozen=True, kw_only=True)
class OwnerMove(ABC):
    """
    The one thing a step waits on the owner for.
    """

    after: tuple[DependencyReference, ...] = ()
    """
    The steps that come before the owner's move.
    """

    release_by_awaited: Mapping[DependencyReference, DependencyRelease] = field(
        default_factory=dict
    )
    """
    What the move waits for of each step in :attr:`after`; ready for review when absent.
    """

    @property
    @abstractmethod
    def summary(self) -> str:
        """
        The move, as a sentence fragment.
        """

    @property
    @abstractmethod
    def commands(self) -> tuple[str, ...]:
        """
        The commands the owner runs to make the move, in order.
        """

    @abstractmethod
    def waiting_phrase_of(self, release: DependencyRelease) -> str:
        """
        :param release: What the move waits for of a step in :attr:`after`.
        :return: The words that follow that step's name.
        """

    @property
    def description(self) -> str:
        """
        The move as a sentence fragment, naming what it comes after.
        """
        if not self.after:
            return self.summary
        names_by_phrase: dict[str, list[str]] = {}
        for reference in self.after:
            release = self.release_by_awaited.get(
                reference, DependencyRelease.READY_FOR_REVIEW
            )
            names_by_phrase.setdefault(self.waiting_phrase_of(release), []).append(
                reference.text
            )
        waited = " and ".join(
            f"{', '.join(names)} {phrase}" for phrase, names in names_by_phrase.items()
        )
        return f"{self.summary} after {waited}"


@dataclass(frozen=True, kw_only=True)
class PullRequestMove(OwnerMove):
    """
    What a step's pull request waits on the owner for.
    """

    situation: OwnerSituation
    """
    What the pull request waits for.
    """

    pull_request_number: int
    """
    The pull request the owner acts on.
    """

    @property
    def summary(self) -> str:
        return self.situation.format(number=self.pull_request_number)

    @property
    def commands(self) -> tuple[str, ...]:
        return ()

    def waiting_phrase_of(self, release: DependencyRelease) -> str:
        return "merges"


@dataclass(frozen=True, kw_only=True)
class OwnerPerformedStep(OwnerMove):
    """
    A step the owner carries out by hand.
    """

    title: str
    """
    The title of the item the owner performs.
    """

    step_commands: tuple[str, ...]
    """
    The commands the item's plan records for it, in order.
    """

    @property
    def summary(self) -> str:
        return self.title

    @property
    def commands(self) -> tuple[str, ...]:
        return self.step_commands

    def waiting_phrase_of(self, release: DependencyRelease) -> str:
        match release:
            case DependencyRelease.READY_FOR_REVIEW:
                return "is ready"
            case DependencyRelease.MERGED:
                return "merges"
            case DependencyRelease.PUSHES_DONE:
                return "has its pushes done"


# %% steps


@dataclass(frozen=True)
class PathStep:
    """
    One item on a goal's path.
    """

    resolved: ResolvedDependency
    """
    The item, the plan holding it and the reference the path names it by.
    """

    dependencies: tuple[DependencyReference, ...]
    """
    The steps this one depends on, in the order its plan writes them.
    """

    awaited: tuple[DependencyReference, ...]
    """
    The dependencies a not-started step still waits for: those not ready to build on.
    """

    action: ItemAction | None
    """
    What carries the step out now; ``None`` while it waits, and once it is finished.
    """

    owner_move: OwnerMove | None = None
    """
    What the step's pull request waits on the owner for, or ``None`` when nothing.
    """

    awaited_merges: tuple[DependencyReference, ...] = ()
    """
    The entries of :attr:`awaited` the step needs merged, not only out of draft.
    """

    awaited_pushes: tuple[DependencyReference, ...] = ()
    """
    The entries of :attr:`awaited` whose pushes the step needs done.
    """

    closing_command: str | None = None
    """
    The command that records the step as done once it is carried out, or ``None`` for a
    step its pull request's merge finishes.
    """

    @property
    def reference(self) -> DependencyReference:
        """
        The step's item, named with its plan.
        """
        return self.resolved.reference

    @property
    def item(self) -> Item:
        """
        The step's item.
        """
        return self.resolved.item

    @property
    def pull_request_reference(self) -> PullRequestReference | None:
        """
        The item's pull request in its plan's repository, if it has one.
        """
        if self.item.pull_request_number is None:
            return None
        return PullRequestReference(
            Repository.parse(self.resolved.repository), self.item.pull_request_number
        )

    @property
    def is_finished(self) -> bool:
        """
        Whether the item is done or its pull request has merged.
        """
        return self.item.is_effectively_done()

    @property
    def has_pending_done_check(self) -> bool:
        """
        Whether a done check can decide now that the step is done: it has one, is not
        finished and waits for nothing.
        """
        return bool(self.item.done_when) and not self.is_finished and not self.awaited

    @property
    def check_state(self) -> CombinedCheckState | None:
        """
        The verdict over the checks of the item's pull request, or ``None`` when none
        was read.
        """
        record = self.item.pull_request_record
        return record.check_state if record else None

    @property
    def needs_a_session(self) -> bool:
        """
        Whether a session works on the step before its owner does: it can be started, or
        its plan records a status other than in progress, or its pull request's checks
        failed. A recorded blocker alone never decides it.
        """
        if self.action is None:
            return False
        if self.owner_move is None:
            return True
        return (
            self.item.status is not ItemStatus.IN_PROGRESS
            or self.item.has_failed_checks
        )

    @property
    def is_owners_turn(self) -> bool:
        """
        Whether the owner's move is what the step waits for now.
        """
        return (
            self.owner_move is not None
            and not self.owner_move.after
            and not self.needs_a_session
        )

    @property
    def next_move(self) -> str | None:
        """
        What moves the step forward now: a session's command, or the owner's move after
        :data:`OWNER_PREFIX`; ``None`` while it waits.
        """
        if self.needs_a_session:
            return self.action.command
        if self.is_owners_turn:
            return OWNER_PREFIX + self.owner_move.description
        return None

    def report(
        self, position: int, releases: tuple[DependencyReference, ...]
    ) -> PathStepReport:
        """
        :param position: The step's place in the recommended sequence.
        :param releases: The steps that wait for this one.
        :return: The step as a command prints it.
        """
        return PathStepReport(
            position=position,
            reference=self.reference.text,
            next_move=self.next_move,
            title=self.item.title,
            status=self.item.status,
            live_state=self.item.live_state.display_label,
            pull_request_number=self.item.pull_request_number,
            check_state=self.check_state,
            recommended_model=self.item.recommended_model,
            command=self.action.command if self.action else None,
            blockers=self.item.blockers,
            awaited_merges=[reference.text for reference in self.awaited_merges],
            awaited_pushes=[reference.text for reference in self.awaited_pushes],
            owner_move=self.owner_move.description if self.owner_move else None,
            owner_commands=list(self.owner_move.commands) if self.owner_move else [],
            closing_command=self.closing_command,
            releases=[reference.text for reference in releases],
        )


@dataclass(frozen=True)
class PathGroup:
    """
    The unfinished steps of a path that wait for the same items.
    """

    awaited: tuple[DependencyReference, ...]
    """
    What every step of the group waits for; empty for the steps to act on now.
    """

    steps: tuple[PathStep, ...]
    """
    The steps, in dependency order.
    """

    @property
    def heading(self) -> str:
        """
        What the group is called in a printed path.
        """
        if not self.awaited:
            return "Now"
        return "After " + ", ".join(reference.text for reference in self.awaited)

    def report(self, path: GoalPath) -> PathGroupReport:
        """
        :param path: The path the group belongs to.
        :return: The group as a command prints it.
        """
        return PathGroupReport(
            awaited=[reference.text for reference in self.awaited],
            steps=[
                step.report(path.position_of(step), path.references_released_by(step))
                for step in self.steps
            ],
        )


# %% the path


@dataclass(frozen=True)
class GoalPath:
    """
    Every step between the plans as they stand and a goal's targets.
    """

    goal: Goal
    """
    The goal the path leads to.
    """

    steps: tuple[PathStep, ...]
    """
    The targets and everything they depend on, each after the steps it depends on.
    """

    plan_directory: PlanDirectory | None = None
    """
    The plans the steps were read from, which name a reference to their own notes
    without a repository; ``None`` where no reference names a repository.
    """

    @classmethod
    def compute(
        cls,
        goal: Goal,
        plan_directory: PlanDirectory,
        pull_request_source: PullRequestSource,
    ) -> GoalPath:
        """
        :param goal: The goal to reach.
        :param plan_directory: The plans its targets and their dependencies live in.
        :param pull_request_source: Where the items' live state is read from.
        :raises UnresolvedGoalReferenceError: If a target or a dependency names no item.
        :raises graphlib.CycleError: If the dependencies form a cycle.
        :return: The path, with every item's live state classified.
        """
        needed = NeededItems.of_goal(goal, plan_directory)
        needed.refuse_unresolved_references()
        return cls.from_needed_items(needed, pull_request_source)

    @classmethod
    def from_needed_items(
        cls, needed: NeededItems, pull_request_source: PullRequestSource
    ) -> GoalPath:
        """
        :param needed: A goal's items, every reference among them resolved.
        :param pull_request_source: Where the items' live state is read from.
        :raises graphlib.CycleError: If the dependencies form a cycle.
        :return: The path, with every item's live state classified.
        """
        needed.classify_live_states(pull_request_source)
        steps: dict[DependencyReference, PathStep] = {}
        for reference in needed.in_dependency_order():
            steps[reference] = needed.step_of(reference)
        return cls(
            goal=needed.goal,
            steps=tuple(steps.values()),
            plan_directory=needed.plan_directory,
        )

    @cached_property
    def steps_by_reference(self) -> dict[DependencyReference, PathStep]:
        """
        Each of :attr:`steps`, by the reference naming its item.
        """
        return {step.reference: step for step in self.steps}

    @property
    def finished_steps(self) -> tuple[PathStep, ...]:
        """
        The steps whose items are done.
        """
        return tuple(step for step in self.steps if step.is_finished)

    @cached_property
    def groups(self) -> tuple[PathGroup, ...]:
        """
        The unfinished steps grouped by what they wait for, each group after the groups
        holding the steps it waits for.
        """
        distance: dict[DependencyReference, int] = {}
        grouped: dict[tuple[int, tuple[DependencyReference, ...]], list[PathStep]] = {}
        for step in self.steps:
            distance[step.reference] = 1 + max(
                (distance[awaited] for awaited in step.awaited), default=-1
            )
            if not step.is_finished:
                grouped.setdefault((distance[step.reference], step.awaited), []).append(
                    step
                )
        return tuple(
            PathGroup(awaited=awaited, steps=tuple(steps))
            for (_, awaited), steps in sorted(
                grouped.items(), key=lambda entry: entry[0][0]
            )
        )

    def references_released_by(self, step: PathStep) -> tuple[DependencyReference, ...]:
        """
        :param step: A step of the path.
        :return: The steps that wait for its owner's move, in path order; a step waiting
            for its pushes waits for its session instead.
        """
        return tuple(
            waiting.reference
            for waiting in self.steps
            if step.reference in waiting.awaited
            and step.reference not in waiting.awaited_pushes
        )

    @cached_property
    def sequence(self) -> tuple[PathStep, ...]:
        """
        The unfinished steps in the order recommended to carry them out.
        """
        return tuple(step for group in self.groups for step in group.steps)

    def position_of(self, step: PathStep) -> int:
        """
        :param step: An unfinished step of the path.
        :return: Its place in :attr:`sequence`, counted from one.
        """
        return self.sequence.index(step) + 1

    @property
    def owner_steps(self) -> tuple[PathStep, ...]:
        """
        The steps that wait on the owner now, in path order.
        """
        return tuple(step for step in self.steps if step.is_owners_turn)

    @property
    def next_step(self) -> PathStep | None:
        """
        The first step of :attr:`sequence` that a session or the owner can move now, or
        ``None`` when none can.
        """
        return next(
            (step for step in self.sequence if step.next_move is not None), None
        )

    @property
    def summary_line(self) -> str:
        """
        The goal's progress and its next command, as one line.
        """
        next_step = self.next_step
        upcoming = next_step.next_move if next_step else "nothing to act on now"
        owned = len(self.owner_steps)
        waiting = f"; {owned} step(s) wait on you" if owned else ""
        return (
            f"{self.goal.identifier}: {len(self.finished_steps)}/{len(self.steps)} "
            f"steps finished; next: {upcoming}{waiting}"
        )

    @cached_property
    def milestones(self) -> tuple[MilestoneProgress, ...]:
        """
        How far each of the goal's milestones is, in the order the goal lists them.

        :raises MilestoneCycleError: If milestones wait for each other in a circle.
        """
        milestone_map = MilestoneMap.from_path(self)
        waves = milestone_map.waves()
        supporting = milestone_map.supporting_references()
        goal_waits = milestone_map.goal_waits
        steps = {
            milestone.identifier: tuple(
                self.steps_by_reference[reference]
                for reference in milestone_map.item_references_of(milestone)
            )
            for milestone in self.goal.milestones
        }
        done = {
            identifier: all(step.is_finished for step in bundled)
            for identifier, bundled in steps.items()
        }
        return tuple(
            MilestoneProgress(
                milestone=milestone,
                steps=steps[milestone.identifier],
                supporting_steps=tuple(
                    self.steps_by_reference[reference]
                    for reference in supporting[milestone.identifier]
                ),
                awaited=milestone_map.reach[milestone.identifier].awaited,
                awaited_on_goal=goal_waits[milestone.identifier],
                goal_waits_done=all(
                    done[awaited] for awaited in goal_waits[milestone.identifier]
                ),
                wave=waves[milestone.identifier],
            )
            for milestone in self.goal.milestones
        )

    @cached_property
    def lanes(self) -> tuple[LaneProgress, ...]:
        """
        How far each of the goal's lanes is, in the order the goal lists them.
        """
        return tuple(
            LaneProgress(
                lane=lane,
                milestones=tuple(
                    progress
                    for progress in self.milestones
                    if progress.milestone.lane == lane.identifier
                ),
            )
            for lane in self.goal.lanes
        )

    def report(self) -> GoalPathReport:
        """
        :return: The path as a command prints it.
        """
        next_step = self.next_step
        return GoalPathReport(
            goal=self.goal,
            next_move=next_step.next_move if next_step else None,
            groups=[group.report(self) for group in self.groups],
            finished=[step.reference.text for step in self.finished_steps],
            milestones=[progress.report() for progress in self.milestones],
            lanes=[lane.report() for lane in self.lanes],
        )

    def render(self) -> str:
        """
        :return: The path as text: the goal, the next command, then each group's steps.
        """
        report = self.report()
        lines = [f"Goal {self.goal.identifier}: {self.goal.title}"]
        if self.goal.description:
            lines.append(self.goal.description)
        lines += [f"See: {link.title} - {link.url}" for link in self.goal.links]
        lines.append(f"Next: {report.next_move or 'nothing can be acted on now'}")
        for group, group_report in zip(self.groups, report.groups, strict=True):
            lines += ["", group.heading]
            for step in group_report.steps:
                lines += self.step_lines(step)
        if report.finished:
            lines += ["", "Finished: " + ", ".join(report.finished)]
        if report.milestones:
            lines += ["", "Milestones"]
            for milestone in report.milestones:
                lines.append(self.milestone_line(milestone))
                if milestone.milestone.note:
                    lines.append(f"      {milestone.milestone.note}")
        if report.lanes:
            lines += ["", "Lanes"]
            lines += [self.lane_line(lane) for lane in report.lanes]
        return "\n".join(lines)

    @staticmethod
    def lane_line(report: LaneReport) -> str:
        """
        :param report: One reported lane.
        :return: Its line in a printed path: its progress, what is ready, and who
            carries it.
        """
        lane = report.lane
        carried = f" - @{lane.owner}" if lane.owner else " - nobody carries it yet"
        return (
            f"  {lane.identifier} "
            f"({len(report.done_milestones)}/{len(report.milestones)} done, "
            f"{len(report.ready_milestones)} ready): {lane.title}{carried}"
        )

    @staticmethod
    def milestone_line(report: MilestoneReport) -> str:
        """
        :param report: One reported milestone.
        :return: Its line in a printed path: its wave, state, progress and title, and
            the milestones it waits for.
        """
        milestone = report.milestone
        line = (
            f"  wave {report.wave}  [{report.state.value}]  {milestone.identifier}"
            f" ({len(report.finished_items)}/{len(milestone.items)}): "
            f"{milestone.title}"
        )
        if report.awaits:
            line += f"  - after {', '.join(report.awaits)}"
        if report.awaits_on_goal:
            line += f"  - by the goal after {', '.join(report.awaits_on_goal)}"
        return line

    @staticmethod
    def step_lines(step: PathStepReport) -> list[str]:
        """
        :param step: One reported step.
        :return: Its lines in a printed path: its place and state, its title, what
            moves it now, what follows that, and its blockers.
        """
        state = [step.status.value, step.live_state]
        if step.pull_request_number is not None:
            state.append(f"#{step.pull_request_number}")
        if step.check_state is not None:
            state.append(f"CI {step.check_state.value}")
        if step.recommended_model is not None:
            state.append(step.recommended_model.value)
        lines = [
            f"  {step.position}. {step.reference}  [{' · '.join(state)}]",
            f"      {step.title}",
        ]
        session_first = step.next_move == step.command
        if step.command is not None and session_first:
            lines.append(f"      {step.command}")
        if step.owner_move is not None:
            released = (
                f" (releases {', '.join(step.releases)})" if step.releases else ""
            )
            follows = "then " if step.command is not None and session_first else ""
            lines.append(f"      {follows}{OWNER_PREFIX}{step.owner_move}{released}")
        lines += [f"        {command}" for command in step.owner_commands]
        if step.command is not None and not session_first:
            lines.append(f"      for more work on it: {step.command}")
        if step.closing_command is not None:
            lines.append(f"      then: {step.closing_command}")
        if step.awaited_merges:
            lines.append(f"      needs merged: {', '.join(step.awaited_merges)}")
        if step.awaited_pushes:
            lines.append(f"      needs pushes done: {', '.join(step.awaited_pushes)}")
        lines += [f"      blocked: {blocker}" for blocker in step.blockers]
        return lines


# %% milestones


class MilestoneState(StrEnum):
    """
    How far a milestone is, from the first state that holds in member order.
    """

    DONE = "done"
    """
    Every item it bundles is finished.
    """

    BLOCKED = "blocked"
    """
    An unfinished item of it has a blocker recorded on its plan.
    """

    IN_PROGRESS = "in progress"
    """
    An item of it is under way or finished.
    """

    READY = "ready"
    """
    Not started, and a step of it can be started now.
    """

    WAITING = "waiting"
    """
    Not started, and every step of it waits for another.
    """


@dataclass(frozen=True)
class MilestoneProgress:
    """
    One milestone of a goal, with the steps it bundles and what it waits for.
    """

    milestone: GoalMilestone
    """
    The milestone as the goal names it.
    """

    steps: tuple[PathStep, ...]
    """
    The steps of the items it bundles.
    """

    supporting_steps: tuple[PathStep, ...]
    """
    The steps no milestone bundles that this one is the first to need.
    """

    awaited: tuple[str, ...]
    """
    The ids of the milestones whose items its items depend on.
    """

    awaited_on_goal: tuple[str, ...]
    """
    The ids of the milestones it waits for only because the goal says so.
    """

    goal_waits_done: bool
    """
    Whether every milestone of :attr:`awaited_on_goal` is done.
    """

    wave: int
    """
    How many milestones deep it waits, counted from one for those that wait for none.
    """

    @property
    def is_done(self) -> bool:
        """
        Whether every step it bundles is finished.
        """
        return all(step.is_finished for step in self.steps)

    @property
    def state(self) -> MilestoneState:
        """
        How far the milestone is.
        """
        if self.is_done:
            return MilestoneState.DONE
        unfinished = [
            step for step in self.steps + self.supporting_steps if not step.is_finished
        ]
        if any(step.item.blockers for step in unfinished):
            return MilestoneState.BLOCKED
        if any(
            step.is_finished or step.item.status is ItemStatus.IN_PROGRESS
            for step in self.steps
        ):
            return MilestoneState.IN_PROGRESS
        if self.goal_waits_done and any(step.action is not None for step in unfinished):
            return MilestoneState.READY
        return MilestoneState.WAITING

    @property
    def repositories(self) -> tuple[str, ...]:
        """
        The repositories its items' pull requests live in, as ``owner/name``, sorted.
        """
        return tuple(
            sorted(
                {
                    step.resolved.repository
                    for step in self.steps + self.supporting_steps
                }
            )
        )

    def report(self) -> MilestoneReport:
        """
        :return: The milestone as a command prints it.
        """
        return MilestoneReport(
            milestone=self.milestone,
            state=self.state,
            wave=self.wave,
            finished_items=[
                text
                for text, step in zip(self.milestone.items, self.steps, strict=True)
                if step.is_finished
            ],
            supporting_items=[step.reference.text for step in self.supporting_steps],
            awaits=list(self.awaited),
            awaits_on_goal=list(self.awaited_on_goal),
            repositories=list(self.repositories),
        )


@dataclass(frozen=True)
class LaneProgress:
    """
    One lane of a goal, with the milestones it holds.
    """

    lane: GoalLane
    """
    The lane as the goal names it.
    """

    milestones: tuple[MilestoneProgress, ...]
    """
    The progress of its milestones, in goal order.
    """

    def milestones_in(self, state: MilestoneState) -> tuple[MilestoneProgress, ...]:
        """
        :param state: How far a milestone is.
        :return: Its milestones in that state, in goal order.
        """
        return tuple(
            progress for progress in self.milestones if progress.state is state
        )

    def report(self) -> LaneReport:
        """
        :return: The lane as a command prints it.
        """
        return LaneReport(
            lane=self.lane,
            milestones=[progress.milestone.identifier for progress in self.milestones],
            done_milestones=[
                progress.milestone.identifier
                for progress in self.milestones_in(MilestoneState.DONE)
            ],
            ready_milestones=[
                progress.milestone.identifier
                for progress in self.milestones_in(MilestoneState.READY)
            ],
        )


@dataclass(frozen=True)
class MilestoneReach:
    """
    What a milestone's items depend on beyond the milestone itself.
    """

    awaited: tuple[str, ...]
    """
    The ids of the milestones whose items they depend on, in the order first met.
    """

    unbundled: tuple[DependencyReference, ...]
    """
    The items no milestone bundles that they depend on along the way, in the order
    first met.
    """


@dataclass(frozen=True)
class MilestoneMap:
    """
    Which milestone bundles each of a goal's items, and so which milestones wait for
    which; it needs the items' dependencies alone, not their live state.
    """

    goal: Goal
    """
    The goal whose milestones are mapped.
    """

    dependencies: dict[DependencyReference, tuple[DependencyReference, ...]]
    """
    What each item the goal needs depends on, every item named as its path names it.
    """

    plan_directory: PlanDirectory | None
    """
    The plans the items were read from, which name a reference to their own notes
    without a repository; ``None`` where no reference names a repository.
    """

    @classmethod
    def from_path(cls, path: GoalPath) -> MilestoneMap:
        """
        :param path: A goal's path.
        :return: The path's goal's milestones, mapped over its steps.
        """
        return cls(
            goal=path.goal,
            dependencies={step.reference: step.dependencies for step in path.steps},
            plan_directory=path.plan_directory,
        )

    @classmethod
    def from_needed_items(cls, needed: NeededItems) -> MilestoneMap:
        """
        :param needed: A goal's items, every reference among them resolved.
        :return: The goal's milestones, mapped over those items.
        """
        return cls(
            goal=needed.goal,
            dependencies={
                reference: needed.dependencies_of(reference)
                for reference in needed.resolved_by_reference
            },
            plan_directory=needed.plan_directory,
        )

    def item_references_of(
        self, milestone: GoalMilestone
    ) -> tuple[DependencyReference, ...]:
        """
        :param milestone: One of the goal's milestones.
        :return: Its items, named as the path names them, in the order it lists them.
        """
        if self.plan_directory is None:
            return tuple(milestone.item_references)
        return tuple(
            self.plan_directory.local_form_of(reference)
            for reference in milestone.item_references
        )

    @cached_property
    def milestone_by_reference(self) -> dict[DependencyReference, GoalMilestone]:
        """
        The milestone bundling each item that one bundles.
        """
        return {
            reference: milestone
            for milestone in self.goal.milestones
            for reference in self.item_references_of(milestone)
        }

    @cached_property
    def reach(self) -> dict[str, MilestoneReach]:
        """
        Each milestone's reach, by milestone id.
        """
        return {
            milestone.identifier: self.reach_of(milestone)
            for milestone in self.goal.milestones
        }

    def reach_of(self, milestone: GoalMilestone) -> MilestoneReach:
        """
        :param milestone: One of the goal's milestones.
        :return: What its items depend on, followed through items no milestone bundles
            and stopping at the items of other milestones.
        """
        awaited: dict[str, None] = {}
        unbundled: dict[DependencyReference, None] = {}
        pending = list(self.item_references_of(milestone))
        seen = set(pending)
        while pending:
            for dependency in self.dependencies[pending.pop()]:
                owner = self.milestone_by_reference.get(dependency)
                if owner is not None and owner is not milestone:
                    awaited[owner.identifier] = None
                    continue
                if dependency in seen:
                    continue
                seen.add(dependency)
                pending.append(dependency)
                if owner is None:
                    unbundled[dependency] = None
        return MilestoneReach(awaited=tuple(awaited), unbundled=tuple(unbundled))

    @property
    def goal_waits(self) -> dict[str, tuple[str, ...]]:
        """
        The ids of the milestones each milestone waits for only because the goal says
        so, by milestone id.
        """
        return {
            milestone.identifier: tuple(
                awaited
                for awaited in dict.fromkeys(milestone.after)
                if awaited not in self.reach[milestone.identifier].awaited
            )
            for milestone in self.goal.milestones
        }

    @property
    def waits(self) -> dict[str, tuple[str, ...]]:
        """
        The ids of the milestones each milestone waits for, through the plans or on the
        goal's say, by milestone id.
        """
        goal_waits = self.goal_waits
        return {
            name: reach.awaited + goal_waits[name] for name, reach in self.reach.items()
        }

    def circle(self) -> tuple[str, ...]:
        """
        :return: The first milestones found waiting for each other in a circle, each
            waiting for the next and the last for the first; empty when there is none.
        """
        waits = self.waits
        finished: set[str] = set()
        for start in waits:
            trail = [start]
            pending = [iter(waits[start])]
            while pending:
                following = next(pending[-1], None)
                if following is None:
                    finished.add(trail.pop())
                    pending.pop()
                    continue
                if following in trail:
                    return tuple(trail[trail.index(following) :])
                if following not in finished:
                    trail.append(following)
                    pending.append(iter(waits[following]))
        return ()

    def refuse_circle(self) -> None:
        """
        :raises MilestoneCycleError: If milestones wait for each other in a circle.
        """
        circle = self.circle()
        if circle:
            raise MilestoneCycleError(
                goal_identifier=self.goal.identifier, milestone_identifiers=circle
            )

    def waves(self) -> dict[str, int]:
        """
        :raises MilestoneCycleError: If milestones wait for each other in a circle.
        :return: Each milestone's wave by id: one for those that wait for none, else one
            after the latest wave it waits for.
        """
        self.refuse_circle()
        waits = self.waits
        wave: dict[str, int] = {}
        for identifier in TopologicalSorter(waits).static_order():
            wave[identifier] = 1 + max(
                (wave[awaited] for awaited in waits[identifier]), default=0
            )
        return wave

    def supporting_references(self) -> dict[str, tuple[DependencyReference, ...]]:
        """
        :return: The unbundled items each milestone is the first in goal order to
            reach, by milestone id.
        """
        claimed: set[DependencyReference] = set()
        supporting = {}
        for milestone in self.goal.milestones:
            first = tuple(
                reference
                for reference in self.reach[milestone.identifier].unbundled
                if reference not in claimed
            )
            claimed.update(first)
            supporting[milestone.identifier] = first
        return supporting


# %% the items a goal needs


@dataclass
class NeededItems:
    """
    A goal's targets and everything they depend on, resolved across plans.
    """

    goal: Goal
    """
    The goal whose items these are.
    """

    resolved_by_reference: dict[DependencyReference, ResolvedDependency]
    """
    Every needed item, by the reference naming it with its plan.
    """

    unresolved: list[UnresolvedGoalReferenceError] = field(default_factory=list)
    """
    The references among the targets and their dependencies that name no item.
    """

    plan_directory: PlanDirectory | None = None
    """
    The plans the references were resolved against, which know the repository of their
    own notes; ``None`` where no reference names a repository.
    """

    @classmethod
    def of_goal(cls, goal: Goal, plan_directory: PlanDirectory) -> NeededItems:
        """
        :param goal: The goal to reach.
        :param plan_directory: The plans its items live in.
        :return: The targets and, transitively, everything they depend on that
            resolves, with the references that do not in :attr:`unresolved`.
        """
        needed = cls(goal=goal, resolved_by_reference={}, plan_directory=plan_directory)
        pending = [
            (plan_directory.local_form_of(reference), "the goal's targets")
            for reference in goal.target_references
        ]
        while pending:
            reference, named_by = pending.pop()
            if reference in needed.resolved_by_reference:
                continue
            resolved = plan_directory.resolve(reference)
            if not isinstance(resolved, ResolvedDependency):
                needed.unresolved.append(
                    UnresolvedGoalReferenceError(
                        goal.identifier, reference.text, named_by
                    )
                )
                continue
            needed.resolved_by_reference[reference] = resolved
            pending += [
                (dependency, reference.text)
                for dependency in needed.dependencies_of(reference)
            ]
        return needed

    def refuse_unresolved_references(self) -> None:
        """
        :raises UnresolvedGoalReferenceError: If a target or a dependency names no item.
        """
        if self.unresolved:
            raise self.unresolved[0]

    def dependencies_of(
        self, reference: DependencyReference
    ) -> tuple[DependencyReference, ...]:
        """
        :param reference: A needed item.
        :return: What it depends on, each named with its plan.
        """
        resolved = self.resolved_by_reference[reference]
        dependencies = tuple(
            (
                entry
                if entry.names_another_plan
                else DependencyReference(entry.item_identifier, resolved.plan.id)
            ).in_notes_of(reference.notes_repository)
            for entry in map(DependencyReference.from_text, resolved.item.depends_on)
        )
        if self.plan_directory is None:
            return dependencies
        return tuple(map(self.plan_directory.local_form_of, dependencies))

    def classify_live_states(self, pull_request_source: PullRequestSource) -> None:
        """
        Fill in the live GitHub state of every needed item.

        :param pull_request_source: Where the items' pull requests are read from.
        """
        live_pull_requests = pull_request_source.live_pull_requests_of(
            PullRequestReference(
                Repository.parse(resolved.repository),
                resolved.item.pull_request_number,
            )
            for resolved in self.resolved_by_reference.values()
            if resolved.item.pull_request_number is not None
        )
        for resolved in self.resolved_by_reference.values():
            resolved.classify_live_state(live_pull_requests)

    def in_dependency_order(self) -> list[DependencyReference]:
        """
        :raises graphlib.CycleError: If the dependencies form a cycle.
        :return: Every needed item, each after the items it depends on.
        """
        return list(
            TopologicalSorter(
                {
                    reference: self.dependencies_of(reference)
                    for reference in sorted(
                        self.resolved_by_reference, key=lambda entry: entry.text
                    )
                }
            ).static_order()
        )

    def step_of(self, reference: DependencyReference) -> PathStep:
        """
        :param reference: A needed item, its live state classified.
        :return: Its step: what it waits for and what carries it out.
        """
        resolved = self.resolved_by_reference[reference]
        dependencies = self.dependencies_of(reference)
        release_by_dependency = {
            dependency: resolved.item.release_needed_from(entry)
            for entry, dependency in zip(
                resolved.item.depends_on, dependencies, strict=True
            )
        }
        awaited: tuple[DependencyReference, ...] = ()
        if resolved.item.status is ItemStatus.NOT_STARTED:
            awaited = tuple(
                dependency
                for dependency, release in release_by_dependency.items()
                if not self.resolved_by_reference[dependency].releases_dependent(
                    release
                )
            )
        action = None
        if not resolved.item.is_effectively_done():
            action = ItemAction.from_item_state(
                resolved.plan.id, resolved.item, dependencies_are_ready=not awaited
            )
        return PathStep(
            resolved=resolved,
            dependencies=dependencies,
            awaited=awaited,
            action=action,
            owner_move=self.owner_move_of(reference, awaited),
            awaited_merges=tuple(
                dependency
                for dependency in awaited
                if release_by_dependency[dependency] is DependencyRelease.MERGED
            ),
            awaited_pushes=tuple(
                dependency
                for dependency in awaited
                if release_by_dependency[dependency] is DependencyRelease.PUSHES_DONE
            ),
            closing_command=self.closing_command_of(reference),
        )

    def closing_command_of(self, reference: DependencyReference) -> str | None:
        """
        :param reference: A needed item, its live state classified.
        :return: The command that records the item as done once it is carried out, or
            ``None`` for an item its pull request's merge finishes.
        """
        item = self.resolved_by_reference[reference].item
        if item.is_effectively_done():
            return None
        if item.done_when:
            return GoalCommandName.CHECK.invocation(self.goal.identifier)
        if item.is_performed_by_owner:
            return GoalCommandName.MARK_DONE.invocation(reference.text)
        return None

    def owner_move_of(
        self, reference: DependencyReference, awaited: tuple[DependencyReference, ...]
    ) -> OwnerMove | None:
        """
        :param reference: A needed item, its live state classified.
        :param awaited: The dependencies the item still waits for.
        :return: What the item waits on the owner for, or ``None`` when nothing.
        """
        item = self.resolved_by_reference[reference].item
        if item.is_effectively_done():
            return None
        if item.is_performed_by_owner:
            return OwnerPerformedStep(
                title=item.title,
                step_commands=tuple(item.commands),
                after=awaited,
                release_by_awaited={
                    dependency: release
                    for entry, dependency in zip(
                        item.depends_on, self.dependencies_of(reference), strict=True
                    )
                    if (release := item.release_needed_from(entry))
                    is not DependencyRelease.READY_FOR_REVIEW
                },
            )
        if item.live_state is LiveState.OPEN_DRAFT:
            return PullRequestMove(
                situation=OwnerSituation.DRAFT_AWAITING_REVIEW,
                pull_request_number=item.pull_request_number,
            )
        if item.live_state is not LiveState.OPEN_READY:
            return None
        return PullRequestMove(
            situation=OwnerSituation.READY_TO_MERGE,
            pull_request_number=item.pull_request_number,
            after=tuple(
                dependency
                for dependency in self.dependencies_of(reference)
                if not self.resolved_by_reference[dependency].item.is_effectively_done()
            ),
        )
