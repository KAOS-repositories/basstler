"""
A plan's items as one comment on its tracking issue shows them, kept current in place,
for a repository whose plans the published site leaves out.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated

from basstler.class_property import classproperty
from basstler.github.client import GitHubFullClient, GitHubResponse
from basstler.github.issue import IssueComment, IssueCommentEdit, PostedIssueComment
from basstler.github.post import GitHubPost, PostSection
from basstler.github.repository import HasRepository
from basstler.plan.model import ItemStatus
from basstler.plan.model_alias import ModelAlias
from basstler.plan_site.cards import ItemAction, ItemCard, StartNowAction
from basstler.plan_site.locations import SiteTemplate
from basstler.plan_site.plan_rendering import PlanRendering
from basstler.render_common import TemplatePage

# %% the post


class PlanBoardPost(GitHubPost):
    """
    One plan's board: a table per wave, a column per track and a card per item.
    """

    plan_identifier: Annotated[str, PostSection("Plan")]
    """
    The id of the plan the board shows, which tells its comment apart from another
    plan's on the same issue.
    """

    board: Annotated[str, PostSection("Items")]
    """
    The board's tables, in Markdown and HTML.
    """


# %% what a card shows


class StatusSymbol(StrEnum):
    """
    The symbol a card's status label opens with, named as the :class:`ItemStatus` it
    stands for.
    """

    NOT_STARTED = "⚪"
    IN_PROGRESS = "🟡"
    BLOCKED = "🔴"
    DEFERRED = "⏸️"
    DONE = "✅"

    @classmethod
    def label_of(cls, status: ItemStatus) -> str:
        """
        :param status: An item's status.
        :return: Its label on a card.
        """
        return f"{cls[status.name]} {status.value.capitalize()}"


class ModelSymbol(StrEnum):
    """
    The symbol a card's model label opens with, named as the :class:`ModelAlias` it
    stands for.
    """

    OPUS = "🧠"
    SONNET = "🎵"
    HAIKU = "🍃"

    @classproperty
    def unrecommended_label(cls) -> str:
        """
        The model label of an item that recommends no model.
        """
        return "❔ No model"

    @classmethod
    def label_of(cls, model: ModelAlias | None) -> str:
        """
        :param model: The model an item recommends, ``None`` when it recommends none.
        :return: Its label on a card.
        """
        if model is None:
            return cls.unrecommended_label
        return f"{cls[model.name]} {model.label}"


@dataclass(frozen=True)
class BoardCard:
    """
    What one item's card on the board shows beyond the item itself.
    """

    card: ItemCard
    """
    The item's card on the plan site, whose action the board shows.
    """

    plan_identifier: str
    """
    The id of the plan the item is in.
    """

    @property
    def labels(self) -> list[str]:
        """
        :return: The item's status, model and pull request labels, the last left out
            when it has no pull request.
        """
        item = self.card.item
        labels = [
            StatusSymbol.label_of(item.status),
            ModelSymbol.label_of(item.recommended_model),
        ]
        if item.pull_request_number is not None:
            labels.append(f"🔗 #{item.pull_request_number}")
        return labels

    @property
    def waiting_dependencies(self) -> list[str]:
        """
        :return: The ``depends_on`` entries a not-started item without the site's
            action waits on, empty for any other item.
        """
        if self.card.item.status is not ItemStatus.NOT_STARTED or self.card.action:
            return []
        return [
            chip.dependency.reference.text
            for chip in self.card.dependency_chips
            if not chip.dependency.is_ready_to_unblock_dependents()
        ]

    @property
    def action(self) -> ItemAction | None:
        """
        :return: The site's action for the item; for a not-started item waiting on
            dependencies, the start it gets once they land; ``None`` for a done item.
        """
        if self.card.action is not None or not self.waiting_dependencies:
            return self.card.action
        waiting = self.waiting_dependencies
        verb = "lands" if len(waiting) == 1 else "land"
        item = self.card.item
        return StartNowAction(
            label=f"Start once {', '.join(waiting)} {verb}",
            plan_id=self.plan_identifier,
            item_identifier=item.identifier,
            recommended_model=item.recommended_model,
        )


# %% the board


@dataclass(kw_only=True)
class PlanBoard(PlanRendering, TemplatePage):
    """
    Renders one plan's board from its live pull request state.
    """

    @classproperty
    def template(cls) -> str:
        return SiteTemplate.PLAN_BOARD.name

    def render(self) -> PlanBoardPost:
        """
        :return: The plan's board, as the post its tracking issue holds.
        """
        cards = {
            identifier: BoardCard(card, self.plan.id)
            for identifier, card in self.classify_items().items()
        }
        board = self.render_template(
            plan=self.plan,
            waves=self.wave_sections(),
            cards=cards,
        )
        return PlanBoardPost(plan_identifier=self.plan.id, board=board.strip())


# %% the comment holding it


class BoardUpdate(StrEnum):
    """
    What updating a plan's board did to its tracking issue.
    """

    POSTED = "posted"
    """
    The issue held no board of the plan, so one was posted.
    """

    EDITED = "edited"
    """
    The board's comment showed an older board, and now shows this one.
    """

    UNCHANGED = "unchanged"
    """
    The board's comment already showed this board.
    """


@dataclass(frozen=True)
class BoardWrite:
    """
    How a plan's board was updated, and GitHub's answer to the write it took.
    """

    update: BoardUpdate
    """
    What the update did.
    """

    response: GitHubResponse | None
    """
    GitHub's answer to the write, ``None`` when nothing was written.
    """


@dataclass(frozen=True)
class TrackingIssueBoard(HasRepository):
    """
    Keeps each plan's board in one comment on the plan's tracking issue, edited in
    place.
    """

    issue_number: int
    """
    The tracking issue's number.
    """

    github: GitHubFullClient
    """
    What reads the issue's comments and writes the board.
    """

    def update(self, post: PlanBoardPost) -> BoardWrite:
        """
        :param post: The plan's current board.
        :return: How the board was updated; a refused write is on its response.
        """
        posted = self.posted_board_of(post.plan_identifier)
        if posted is None:
            comment = IssueComment(self.repository, self.issue_number, post)
            return BoardWrite(BoardUpdate.POSTED, self.github.attempt_send(comment))
        if PlanBoardPost.from_markdown(posted.body) == post:
            return BoardWrite(BoardUpdate.UNCHANGED, None)
        edit = IssueCommentEdit(self.repository, posted.identifier, post)
        return BoardWrite(BoardUpdate.EDITED, self.github.attempt_send(edit))

    def posted_board_of(self, plan_identifier: str) -> PostedIssueComment | None:
        """
        :param plan_identifier: A plan's id.
        :return: The first comment on the issue holding that plan's board, ``None``
            when none does.
        """
        comments = self.github.get_entries(
            self.repository.issue_comments_path(self.issue_number)
        )
        return next(
            (
                comment
                for comment in map(PostedIssueComment.from_json, comments)
                if PlanBoardPost.is_marked_in(comment.body)
                and PlanBoardPost.from_markdown(comment.body).plan_identifier
                == plan_identifier
            ),
            None,
        )
