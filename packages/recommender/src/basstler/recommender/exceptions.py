"""
The ways the owner's priority policy can break a rule the ranking relies on.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass

from basstler.exceptions import DataclassException
from basstler.plan.work_classification import ItemKind

# %% the violations


class PolicyViolation(DataclassException, ValueError, ABC):
    """
    Raised when the policy file breaks a rule its schema alone does not state.
    """


@dataclass
class IncompleteKindOrder(PolicyViolation):
    """
    Raised when the kind order does not name every item kind exactly once.
    """

    kind_order: tuple[ItemKind, ...]
    """
    The kind order as the file lists it.
    """

    def error_message(self) -> str:
        return f"the kind order names {', '.join(self.kind_order)}"

    def suggest_correction(self) -> str:
        return f"list each of {', '.join(ItemKind)} once, the one ranked first leading"


@dataclass
class RepeatedName(PolicyViolation):
    """
    Raised when two entries of one list share the name the list tells them apart by.
    """

    names: tuple[str, ...]
    """
    Every name more than one entry carries.
    """

    def error_message(self) -> str:
        return f"named more than once: {', '.join(self.names)}"

    def suggest_correction(self) -> str:
        return "merge the entries sharing a name into one, or rename one of them"


@dataclass
class SharesOverWhole(PolicyViolation):
    """
    Raised when the weekly targets ask for more than all of a week's points.
    """

    total_share: float
    """
    What the targets' shares add up to.
    """

    def error_message(self) -> str:
        return f"the weekly targets' shares add up to {self.total_share}, more than 1"

    def suggest_correction(self) -> str:
        return "lower the shares until they add up to 1 at most"


@dataclass
class SizeBucketsOutOfOrder(PolicyViolation):
    """
    Raised when a size bucket other than the last does not end above the one before it.
    """

    most_changed_lines: tuple[int | None, ...]
    """
    Where each bucket but the last ends, in the file's order; ``None`` for one that
    does not end.
    """

    def error_message(self) -> str:
        bounds = ", ".join(str(bound) for bound in self.most_changed_lines)
        return f"the size buckets end at {bounds}, not each above the one before"

    def suggest_correction(self) -> str:
        return (
            "list the buckets smallest first, each but the last with a "
            "most_changed_lines above the one before"
        )


@dataclass
class SizePointsNotRising(PolicyViolation):
    """
    Raised when a size bucket counts no more points than the one before it.
    """

    points: tuple[int, ...]
    """
    The points of each bucket, in the file's order.
    """

    def error_message(self) -> str:
        points = ", ".join(str(bucket_points) for bucket_points in self.points)
        return (
            f"the size buckets count {points} points, not each more than the one before"
        )

    def suggest_correction(self) -> str:
        return "give each bucket more points than the one before it"


@dataclass
class SizeWithoutBucket(PolicyViolation):
    """
    Raised when the last size bucket ends, so the largest changes fall in none.
    """

    largest_bucket_name: str
    """
    The name of the last bucket, which ends.
    """

    def error_message(self) -> str:
        return f"the last size bucket, {self.largest_bucket_name}, ends"

    def suggest_correction(self) -> str:
        return f"leave most_changed_lines out of {self.largest_bucket_name}"


@dataclass
class TopicWithoutMatch(PolicyViolation):
    """
    Raised when a topic names no repository, path, label or keyword it matches.
    """

    topic_name: str
    """
    The name of the topic that matches nothing.
    """

    def error_message(self) -> str:
        return f"topic {self.topic_name} matches no work"

    def suggest_correction(self) -> str:
        return (
            f"give {self.topic_name} a repository, path pattern, label or keyword, or "
            "remove it"
        )


@dataclass
class UndeclaredFocusArea(PolicyViolation):
    """
    Raised when a weekly target names a focus area the project's playbook does not
    declare, so no item can serve it.
    """

    focus_area_names: tuple[str, ...]
    """
    The targets' area names the playbook does not declare.
    """

    declared_area_names: tuple[str, ...]
    """
    The names of the areas the playbook declares.
    """

    def error_message(self) -> str:
        return (
            "the weekly targets name focus areas the playbook does not declare: "
            f"{', '.join(self.focus_area_names)}"
        )

    def suggest_correction(self) -> str:
        declared = ", ".join(self.declared_area_names) or "none so far"
        return (
            f"name one of the playbook's focus areas ({declared}), or declare the area "
            "in the project's playbook"
        )
