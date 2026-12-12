"""
A structural change to a plan, proposed on its tracking issue as a post naming each edit
it makes to the plan's items.
"""

from __future__ import annotations

from abc import ABC
from typing import Annotated, Any, Literal

from pydantic import ConfigDict, Field, SerializerFunctionWrapHandler, model_serializer

from basstler.github.post import GitHubPost, PostSection, YAMLCodeBlock
from basstler.json_model import ValidatedJSONModel
from basstler.plan.model_alias import ModelAlias

# %% edits


class PlanEdit(ValidatedJSONModel, ABC, config=ConfigDict(extra="forbid")):
    """
    One change a structural change makes to one item of the plan, its kind named by its
    ``change`` tag; a field left ``None`` is one the edit leaves as it is, and a key the
    edit does not read is refused.
    """

    item: str
    """
    The identifier of the item the edit changes.
    """

    @model_serializer(mode="wrap")
    def write_changed_fields(
        self, serialize: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        """
        :param serialize: Writes every field of the edit.
        :return: The fields the edit sets, without those it leaves as they are.
        """
        return {
            key: value for key, value in serialize(self).items() if value is not None
        }


# %% fields several edits set


class HasTitle(PlanEdit, ABC):
    """
    An edit setting the item's title.
    """

    title: str
    """
    What the item does once the edit is applied.
    """


class HasTrack(PlanEdit, ABC):
    """
    An edit setting the item's track.
    """

    track: str
    """
    The identifier of the track the item is on once the edit is applied.
    """


class HasDependencies(PlanEdit, ABC):
    """
    An edit setting every item the item depends on.
    """

    depends_on: tuple[str, ...]
    """
    Every item it depends on once the edit is applied, written as
    :attr:`.ManifestKey.DEPENDS_ON` writes them.
    """


# %% the kinds of edit


class ItemAdded(HasDependencies, HasTrack, HasTitle):
    """
    A new item added to the plan.
    """

    recommended_model: ModelAlias
    """
    The model suited to the item's difficulty.
    """

    change: Literal["added"] = "added"
    """
    The tag naming the edit.
    """


class ItemRemoved(PlanEdit):
    """
    An item taken out of the plan without landing.
    """

    change: Literal["removed"] = "removed"
    """
    The tag naming the edit.
    """


class ItemMoved(HasTrack):
    """
    An item moved to another track, of this plan or another.
    """

    plan: str | None = None
    """
    The identifier of the plan it moves to; ``None`` when it stays in this plan.
    """

    change: Literal["moved"] = "moved"
    """
    The tag naming the edit.
    """


class ItemRescoped(HasTitle):
    """
    An item whose work is redrawn.
    """

    notes: str | None = None
    """
    The item's new notes; ``None`` keeps the notes it has.
    """

    change: Literal["rescoped"] = "rescoped"
    """
    The tag naming the edit.
    """


class DependenciesRewired(HasDependencies):
    """
    An item made to depend on another set of items.
    """

    change: Literal["dependencies-rewired"] = "dependencies-rewired"
    """
    The tag naming the edit.
    """


type AnyPlanEdit = Annotated[
    ItemAdded | ItemRemoved | ItemMoved | ItemRescoped | DependenciesRewired,
    Field(discriminator="change"),
]
"""
An edit of any kind, read as the kind its ``change`` tag names.
"""

# %% the proposal


class StructuralChangeProposalPost(GitHubPost):
    """
    The comment on a plan's tracking issue proposing a structural change: why, and each
    edit it makes to the plan.
    """

    reason: Annotated[str, PostSection("What changes and why")]
    """
    What the change does to the plan and why, in prose.
    """

    edits: Annotated[
        tuple[AnyPlanEdit, ...], PostSection("Plan edits"), YAMLCodeBlock()
    ]
    """
    Each edit to the plan, in the order a session applies them.
    """
