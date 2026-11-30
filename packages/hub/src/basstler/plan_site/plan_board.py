"""
A plan's items as one comment on its tracking issue shows them, kept current in place,
for a repository whose plans the published site leaves out.

Usage:
    python -m basstler.plan_site.plan_board update <owner/name> [--notes-branch <branch>]
    python -m basstler.plan_site.plan_board sync [--project-root <checkout>]
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Annotated

from cyclopts import App

from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubFullClient, GitHubResponse, GitHubRestClient
from basstler.github.issue import IssueComment, IssueCommentEdit, PostedIssueComment
from basstler.github.post import GitHubPost, PostSection
from basstler.github.pull_request_source import (
    GitHubPullRequestSource,
    PullRequestSource,
)
from basstler.github.remote import GitHubRemote
from basstler.github.repository import GitHubAddress, HasRepository, Repository
from basstler.github.repository_option import RepositoryArgument
from basstler.github.repository_visibility import RepositoryVisibility
from basstler.personal_notes.branch import PersonalNotesLocation
from basstler.plan.dependencies import DependencyResolver, PlanDirectory
from basstler.plan.exceptions import PlanValidationError
from basstler.plan.model import ItemStatus
from basstler.plan.model_alias import ModelAlias
from basstler.plan.structure import Plan
from basstler.plan.validation import PlanValidator
from basstler.plan_site.__main__ import PlanSource
from basstler.plan_site.hub import NotesBranch
from basstler.shell_configuration import PersonalNotesSetting
from basstler.standard_streams import StandardStreamHandler
from basstler.plan_site.cards import ItemAction, ItemCard, StartNowAction, WaveSection
from basstler.plan_site.locations import SiteTemplate
from basstler.plan_site.plan_rendering import PlanRendering
from basstler.render_common import TemplatePage

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

# %% the post

MAXIMUM_COMMENT_LENGTH = 65536
"""
The most characters GitHub takes in an issue comment's body.
"""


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

    @classmethod
    def names_plan(cls, markdown: str, plan_identifier: str) -> bool:
        """
        :param markdown: A comment's body, which may be edited by hand.
        :param plan_identifier: A plan's id.
        :return: Whether the body is a board of that plan, read off its marker and the
            first line of its plan section alone, whatever the rest holds.
        """
        lines = markdown.splitlines()
        heading = cls.sections["plan_identifier"].heading
        if not cls.is_marked_in(markdown) or heading not in lines:
            return False
        after_heading = lines[lines.index(heading) + 1 :]
        named = next((line.strip() for line in after_heading if line.strip()), None)
        return named == plan_identifier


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
            labels.append(self.pull_request_label_of(item.pull_request_number))
        return labels

    @staticmethod
    def pull_request_label_of(number: int) -> str:
        """
        :param number: An item's pull request number.
        :return: Its label on a card.
        """
        return f"🔗 #{number}"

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
        waves = self.wave_sections()
        post = self.post_of(cards, waves, shows_notes=True)
        if len(post.markdown) <= MAXIMUM_COMMENT_LENGTH:
            return post
        return self.post_of(cards, waves, shows_notes=False)

    def post_of(
        self,
        cards: dict[str, BoardCard],
        waves: list[WaveSection],
        shows_notes: bool,
    ) -> PlanBoardPost:
        """
        :param cards: Each item's card, by item id.
        :param waves: The plan's waves, holding its tracks and their items.
        :param shows_notes: Whether each card folds its item's notes and blockers in;
            ``False`` says on the board that they are left out.
        :return: The board, as the post its tracking issue holds.
        """
        board = self.render_template(
            plan=self.plan, waves=waves, cards=cards, shows_notes=shows_notes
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
        if posted.body.strip() == post.markdown.strip():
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
                if PlanBoardPost.names_plan(comment.body, plan_identifier)
            ),
            None,
        )


# %% every plan of a repository


@dataclass(frozen=True)
class RepositoryBoards:
    """
    Keeps the board of every valid plan on a repository's notes branch that names a
    tracking issue current on that issue.
    """

    notes: NotesBranch
    """
    The repository's notes branch, which holds its plans.
    """

    pull_request_source: PullRequestSource
    """
    Where the live pull request state comes from.
    """

    github: GitHubFullClient
    """
    What reads and writes the tracking issues' comments.
    """

    def update(self) -> bool:
        """
        Update each plan's board, logging what each update did.

        :return: Whether GitHub took every write.
        """
        plans_directory = self.notes.check_out_plans()
        plan_directory = PlanDirectory(plans_directory)
        accepted = True
        for source in PlanSource.every_plan_in(plans_directory):
            problems = PlanValidator(source.manifest, plan_directory).problems
            if problems:
                logger.warning(
                    f"{source.directory_name} has no board: "
                    f"{PlanValidationError(problems).error_message()}"
                )
                continue
            plan = Plan.from_mapping(source.manifest)
            if plan.tracking_issue is None:
                logger.info(f"{plan.id} has no board: it names no tracking issue")
                continue
            accepted &= self.update_board(plan, plan_directory)
        return accepted

    @classmethod
    def update_fetched(
        cls,
        repository: Repository,
        clone_url: str,
        notes_branch: str,
        pull_request_source: PullRequestSource,
        github: GitHubFullClient,
    ) -> bool:
        """
        Fetch a repository's notes branch, then update its boards.

        :param repository: The repository whose notes branch holds the plans.
        :param clone_url: The URL git fetches it from.
        :param notes_branch: The notes branch.
        :param pull_request_source: Where the live pull request state comes from.
        :param github: What reads and writes the tracking issues' comments.
        :return: Whether the notes were fetched and GitHub took every write.
        """
        with tempfile.TemporaryDirectory() as scratch:
            notes = NotesBranch.fetch_from_url(
                repository, clone_url, notes_branch, Path(scratch)
            )
            if notes is None:
                return False
            return cls(notes, pull_request_source, github).update()

    def update_board(self, plan: Plan, plan_directory: PlanDirectory) -> bool:
        """
        :param plan: A valid plan naming its tracking issue.
        :param plan_directory: The plans its ``depends_on`` entries resolve against.
        :return: Whether GitHub took the write, or none was needed; no board is written
            on an issue of a repository that is not private.
        """
        tracking_repository = Repository.parse(plan.default_repository)
        visibility = RepositoryVisibility.read_from(self.github, tracking_repository)
        if visibility is RepositoryVisibility.UNREADABLE:
            logger.error(
                f"{plan.id} has no board: GitHub does not tell whether "
                f"{tracking_repository} is private"
            )
            return False
        if visibility is not RepositoryVisibility.PRIVATE:
            logger.info(
                f"{plan.id} has no board: its tracking issue is on {visibility} "
                f"{tracking_repository}, where a private plan is never posted"
            )
            return True
        references = DependencyResolver(plan, plan_directory).pull_request_references
        board = PlanBoard(
            plan=plan,
            live_pull_requests=self.pull_request_source.live_pull_requests_of(
                references
            ),
            plan_directory=plan_directory,
        ).render()
        issue = TrackingIssueBoard(
            tracking_repository, plan.tracking_issue, self.github
        )
        write = issue.update(board)
        if write.response is not None and write.response.failure is not None:
            logger.error(
                f"{plan.id}: the board on {issue.repository}#{issue.issue_number} was "
                f"not {write.update}: {write.response.failure.error_message()}"
            )
            return False
        logger.info(
            f"{plan.id}: board {write.update} on {issue.repository}#{issue.issue_number}"
        )
        return True


# %% a session's checkout


@dataclass(frozen=True)
class CheckoutBoards:
    """
    The boards of the plans a checkout's personal notes hold, kept only while the
    repository holding the notes is private; the plan site shows any other's plans.
    """

    git: GitCommandRunner
    """
    The checkout whose personal-notes settings name the notes.
    """

    github: GitHubFullClient
    """
    What reads the notes repository's visibility, and reads and writes the tracking
    issues' comments.
    """

    def update(self, pull_request_source: PullRequestSource) -> bool:
        """
        :param pull_request_source: Where the live pull request state comes from.
        :return: Whether every board is current or none is kept, ``False`` when the
            notes' visibility is unknown, they cannot be fetched or GitHub refused a
            write.
        """
        location = PersonalNotesLocation.resolve(self.git.working_directory, os.environ)
        remote = GitHubRemote(self.git, location.remote)
        repository = remote.github_repository
        if repository is None:
            logger.info(f"{location.remote} is not on GitHub, so it keeps no boards")
            return True
        visibility = RepositoryVisibility.read_from(self.github, repository)
        if visibility is RepositoryVisibility.UNREADABLE:
            logger.error(f"GitHub would not say whether {repository} is private")
            return False
        if visibility is RepositoryVisibility.PUBLIC:
            logger.info(
                f"{repository} is {visibility}, so the plan site shows its plans"
            )
            return True
        return RepositoryBoards.update_fetched(
            repository, remote.url, location.branch, pull_request_source, self.github
        )


# %% the command


class BoardCommand(StrEnum):
    """
    The module's commands.
    """

    UPDATE = "update"
    """
    Update a named repository's boards, as a workflow does.
    """

    SYNC = "sync"
    """
    Update the boards of the checkout's notes repository when it is private, as a
    session's hooks do.
    """


class BoardOption(StrEnum):
    """
    The options of the module's commands, as the command line spells them.
    """

    PROJECT_ROOT = "--project-root"
    """
    The checkout :attr:`BoardCommand.SYNC` reads the personal-notes settings of.
    """


app = App(help=__doc__)
"""
The command.
"""


@app.command(name=BoardCommand.UPDATE)
def update(
    repository: RepositoryArgument,
    *,
    notes_branch: str = PersonalNotesSetting.BRANCH.default,
    remote_root: str = GitHubAddress.WEB.value,
) -> int:
    """
    Update the board of every plan on a repository's notes branch, as the credential
    the environment carries.

    :param repository: The repository whose notes branch holds the plans.
    :param notes_branch: The notes branch.
    :param remote_root: Where the repository is fetched from, as
        :meth:`Repository.clone_url_under` takes it.
    :return: 0 when every board is current, 1 when the notes cannot be fetched or GitHub
        refused a write.
    """
    updated = RepositoryBoards.update_fetched(
        repository,
        repository.clone_url_under(remote_root),
        notes_branch,
        GitHubPullRequestSource.from_environment(),
        GitHubRestClient(),
    )
    return 0 if updated else 1


@app.command(name=BoardCommand.SYNC)
def sync(*, project_root: Path = Path()) -> int:
    """
    Update the boards of the plans the checkout's personal notes hold, when the
    repository holding them is private; the plan site shows any other's plans.

    :param project_root: The checkout whose personal-notes settings name the notes.
    :return: 0 when every board is current or the notes are public, 1 when the notes'
        visibility is unknown, they cannot be fetched or GitHub refused a write.
    """
    boards = CheckoutBoards(GitCommandRunner(project_root), GitHubRestClient())
    return 0 if boards.update(GitHubPullRequestSource.from_environment()) else 1


if __name__ == "__main__":
    app()
