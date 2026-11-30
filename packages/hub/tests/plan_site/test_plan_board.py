"""
Tests for :mod:`basstler.plan_site.plan_board`: a plan's board as its tracking issue
shows it, and the one comment it is kept in.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from basstler.github.issue import IssueComment, IssueCommentEdit, PostedIssueComment
from basstler.github.pull_request_state import (
    LivePullRequests,
    PullRequestRecord,
    PullRequestState,
)
from basstler.github.repository import PullRequestReference, Repository
from basstler.plan.model import ItemStatus
from basstler.plan.model_alias import ModelAlias
from basstler.plan.structure import Plan
from basstler.plan_site.cards import StartNowAction
from basstler.plan_site.plan_board import (
    BoardCard,
    BoardUpdate,
    MAXIMUM_COMMENT_LENGTH,
    ModelSymbol,
    PlanBoard,
    PlanBoardPost,
    RepositoryBoards,
    StatusSymbol,
    TrackingIssueBoard,
)
from basstler.shell_configuration import PersonalNotesSetting
from basstler.text_file import TextFile

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.recorded_client import RecordedGitHubClient
from basstler_testing.recorded_pull_requests import RecordedPullRequestSource
from .test_hub import publish_notes

# %% the plan under test

LIVE_PULL_REQUESTS = LivePullRequests(
    {
        "owner/repo": {
            "1": PullRequestRecord(
                state=PullRequestState.CLOSED,
                merged_at=datetime(2026, 11, 1, tzinfo=UTC),
            ),
            "2": PullRequestRecord(state=PullRequestState.OPEN, draft=True),
        }
    }
)
"""
Item ``landed``'s pull request merged; item ``underway``'s is an open draft.
"""


def board_plan() -> Plan:
    """
    :return: The plan holding every kind of card, read afresh so each test classifies
        its own copy.
    """
    return Plan.from_mapping(
        yaml.safe_load(TextFile(DatasetLocation.PLAN_BOARD_PLAN).read())
    )


def board_cards() -> dict[str, BoardCard]:
    """
    :return: Each item's card on the plan's board, by item id.
    """
    board = PlanBoard(plan=board_plan(), live_pull_requests=LIVE_PULL_REQUESTS)
    return {
        identifier: BoardCard(card, board.plan.id)
        for identifier, card in board.classify_items().items()
    }


def rendered_board() -> PlanBoardPost:
    """
    :return: The plan's board.
    """
    return PlanBoard(plan=board_plan(), live_pull_requests=LIVE_PULL_REQUESTS).render()


# %% labels


@pytest.mark.parametrize("status", list(ItemStatus))
def test_a_status_label_is_its_symbol_then_its_capitalised_value(status):
    """
    Each status reads as its symbol, then its value as a sentence starts.
    """
    assert StatusSymbol.label_of(status) == (
        f"{StatusSymbol[status.name]} {status.value.capitalize()}"
    )


@pytest.mark.parametrize("model", list(ModelAlias))
def test_a_model_label_is_its_symbol_then_its_picker_label(model):
    """
    Each model reads as its symbol, then its name as the model picker shows it.
    """
    assert ModelSymbol.label_of(model) == f"{ModelSymbol[model.name]} {model.label}"


def test_an_item_recommending_no_model_says_so():
    """
    An item without a recommended model is labelled as having none.
    """
    assert ModelSymbol.label_of(None) == ModelSymbol.unrecommended_label


def test_a_card_labels_its_status_model_and_pull_request():
    """
    An item with a pull request shows its status, model and pull request.
    """
    card = board_cards()["underway"]

    assert card.labels == [
        StatusSymbol.label_of(ItemStatus.IN_PROGRESS),
        ModelSymbol.label_of(ModelAlias.SONNET),
        BoardCard.pull_request_label_of(card.card.item.pull_request_number),
    ]


def test_a_card_without_a_pull_request_has_no_pull_request_label():
    """
    An item without a pull request shows only its status and model.
    """
    card = board_cards()["ready"]

    assert card.labels == [
        StatusSymbol.label_of(ItemStatus.NOT_STARTED),
        ModelSymbol.label_of(ModelAlias.HAIKU),
    ]


# %% actions


def test_a_card_takes_the_site_s_action_for_an_item_the_site_offers_one():
    """
    Where the plan site offers an action, the board shows that same action.
    """
    card = board_cards()["ready"]

    assert card.action == card.card.action


def test_a_done_item_has_no_action():
    """
    A done item offers nothing to run.
    """
    assert board_cards()["landed"].action is None


def test_an_item_waiting_on_dependencies_names_them():
    """
    A not-started item names every dependency that is not ready, in order.
    """
    assert board_cards()["waiting"].waiting_dependencies == ["ready", "underway"]


def test_an_item_waiting_on_dependencies_starts_once_they_land():
    """
    A waiting item offers its kickoff command, worded as starting once they land.
    """
    action = board_cards()["waiting"].action

    assert action == StartNowAction(
        label="Start once ready, underway land",
        plan_id=board_plan().id,
        item_identifier="waiting",
    )


def test_an_item_the_site_offers_an_action_waits_on_nothing():
    """
    An item the plan site offers an action names no dependency it waits on.
    """
    assert board_cards()["underway"].waiting_dependencies == []


# %% the rendered board


def test_a_plan_renders_to_its_recorded_board():
    """
    The plan renders to the recorded board, in the layout of business_consulting#162.
    """
    assert rendered_board().board == (
        TextFile(DatasetLocation.PLAN_BOARD_RENDERED).read().strip()
    )


def test_a_board_names_its_plan():
    """
    The board's post names the plan it shows.
    """
    assert rendered_board().plan_identifier == board_plan().id


def test_a_board_reads_back_from_its_markdown():
    """
    A board's Markdown parses back to the same post.
    """
    post = rendered_board()

    assert PlanBoardPost.from_markdown(post.markdown) == post


# %% the comment holding the board

REPOSITORY = Repository("owner", "repo")
ISSUE_NUMBER = 7

OLDER_BOARD_POSITION = 2
"""
Where the recorded comments hold the plan's older board, after a person's comment and
another plan's board.
"""


def recorded_comments() -> list[dict]:
    """
    :return: The tracking issue's recorded comments.
    """
    return json.loads(TextFile(DatasetLocation.PLAN_BOARD_ISSUE_COMMENTS).read())


def issue_answering(
    comments: list[dict],
    repository_details: DatasetLocation = DatasetLocation.REPOSITORY_PRIVATE,
) -> RecordedGitHubClient:
    """
    :param comments: The comments the tracking issue holds.
    :param repository_details: The resource of the tracking issue's repository, private
        unless another is given.
    :return: A client listing them as one page.
    """
    return RecordedGitHubClient(
        responses={
            REPOSITORY.api_path: json.loads(TextFile(repository_details).read())
        },
        pages={REPOSITORY.issue_comments_path(ISSUE_NUMBER): [comments]},
    )


def test_a_plan_s_older_board_is_edited_in_place():
    """
    The comment holding the plan's older board is edited, and nothing is posted.
    """
    github = issue_answering(recorded_comments())
    post = rendered_board()
    older = PostedIssueComment.from_json(recorded_comments()[OLDER_BOARD_POSITION])

    update = TrackingIssueBoard(REPOSITORY, ISSUE_NUMBER, github).update(post)

    assert (update.update, github.writes) == (
        BoardUpdate.EDITED,
        [IssueCommentEdit(REPOSITORY, older.identifier, post)],
    )


def test_a_board_is_posted_when_the_issue_holds_none_of_its_plan():
    """
    An issue holding only other comments gets the board as a new comment.
    """
    comments = recorded_comments()
    del comments[OLDER_BOARD_POSITION]
    github = issue_answering(comments)
    post = rendered_board()

    update = TrackingIssueBoard(REPOSITORY, ISSUE_NUMBER, github).update(post)

    assert (update.update, github.writes) == (
        BoardUpdate.POSTED,
        [IssueComment(REPOSITORY, ISSUE_NUMBER, post)],
    )


def test_a_hand_edited_board_is_replaced():
    """
    A board comment whose sections were edited away is still found by its marker and
    plan id, and edited back into a board.
    """
    post = rendered_board()
    broken = PostedIssueComment(
        body=f"{PlanBoardPost.marker}\n\n"
        f"{PlanBoardPost.sections['plan_identifier'].heading}\n\n"
        f"{post.plan_identifier}\n\nEdited by hand.",
        author_login="octocat",
        created_at="2026-11-04T00:00:00Z",
        identifier=105,
    )
    github = issue_answering([broken.to_json()])

    update = TrackingIssueBoard(REPOSITORY, ISSUE_NUMBER, github).update(post)

    assert (update.update, github.writes) == (
        BoardUpdate.EDITED,
        [IssueCommentEdit(REPOSITORY, broken.identifier, post)],
    )


def test_a_board_its_comment_already_shows_is_not_written():
    """
    A board its comment already shows sends no write.
    """
    post = rendered_board()
    comment = PostedIssueComment(
        body=post.markdown,
        author_login="github-actions[bot]",
        created_at="2026-11-04T00:00:00Z",
        identifier=104,
    )
    github = issue_answering([comment.to_json()])

    update = TrackingIssueBoard(REPOSITORY, ISSUE_NUMBER, github).update(post)

    assert (update.update, github.writes) == (BoardUpdate.UNCHANGED, [])


# %% every plan of a repository


def notes_remote_holding(remotes: Path, files: dict[Path, str]) -> str:
    """
    :param remotes: A directory standing in for GitHub.
    :param files: The plans directory's files, by their path inside it.
    :return: The clone URL of :data:`REPOSITORY`, whose notes branch holds them.
    """
    publish_notes(remotes, REPOSITORY, files)
    return REPOSITORY.clone_url_under(str(remotes))


def recorded_pull_requests() -> RecordedPullRequestSource:
    """
    :return: :data:`LIVE_PULL_REQUESTS`, as a source answering by reference.
    """
    return RecordedPullRequestSource(
        records={
            PullRequestReference(REPOSITORY, int(number)): record
            for number, record in LIVE_PULL_REQUESTS.pull_requests_by_repository[
                REPOSITORY.full_name
            ].items()
        }
    )


def update_fetched(clone_url: str, github: RecordedGitHubClient) -> bool:
    """
    :param clone_url: Where :data:`REPOSITORY`'s notes are fetched from.
    :param github: What answers the tracking issue.
    :return: Whether the boards of the notes' plans were all updated.
    """
    return RepositoryBoards.update_fetched(
        REPOSITORY,
        clone_url,
        PersonalNotesSetting.BRANCH.default,
        recorded_pull_requests(),
        github,
    )


def test_a_repository_s_plan_gets_its_board_on_its_tracking_issue(tmp_path: Path):
    """
    A plan on the notes branch naming a tracking issue has its board posted there.
    """
    clone_url = notes_remote_holding(
        tmp_path,
        {
            Path(board_plan().id) / DatasetLocation.PLAN_BOARD_PLAN.name: TextFile(
                DatasetLocation.PLAN_BOARD_PLAN
            ).read()
        },
    )
    github = issue_answering([])

    assert (update_fetched(clone_url, github), github.writes) == (
        True,
        [IssueComment(REPOSITORY, ISSUE_NUMBER, rendered_board())],
    )


def test_a_plan_naming_no_tracking_issue_gets_no_board(tmp_path: Path):
    """
    A plan without a tracking issue has nowhere to show its board, so nothing is
    written.
    """
    manifest = yaml.safe_load(TextFile(DatasetLocation.PLAN_BOARD_PLAN).read())
    del manifest["tracking_issue"]
    clone_url = notes_remote_holding(
        tmp_path,
        {
            Path(manifest["id"]) / DatasetLocation.PLAN_BOARD_PLAN.name: yaml.safe_dump(
                manifest
            )
        },
    )
    github = issue_answering([])

    assert (update_fetched(clone_url, github), github.writes) == (True, [])


def test_notes_that_cannot_be_fetched_update_no_board(tmp_path: Path):
    """
    A notes remote without the notes branch fails the update and writes nothing.
    """
    github = issue_answering([])

    assert (update_fetched(str(tmp_path / "missing.git"), github), github.writes) == (
        False,
        [],
    )


def test_a_plan_tracked_on_a_public_repository_gets_no_board(tmp_path: Path):
    """
    A private plan is never posted on an issue of a public repository.
    """
    clone_url = notes_remote_holding(
        tmp_path,
        {
            Path(board_plan().id) / DatasetLocation.PLAN_BOARD_PLAN.name: TextFile(
                DatasetLocation.PLAN_BOARD_PLAN
            ).read()
        },
    )
    github = issue_answering([], DatasetLocation.REPOSITORY_NOT_FORK)

    assert (update_fetched(clone_url, github), github.writes) == (True, [])


# %% a board too long for a comment


def test_a_board_too_long_for_a_comment_leaves_the_notes_out():
    """
    When the notes would push the board past GitHub's limit, it is rendered without
    them, and says so.
    """
    plan = board_plan()
    plan.items[1].notes = "a long note " * (MAXIMUM_COMMENT_LENGTH // 10)

    post = PlanBoard(plan=plan, live_pull_requests=LIVE_PULL_REQUESTS).render()

    assert (
        len(post.markdown) <= MAXIMUM_COMMENT_LENGTH,
        "<details>" in post.board,
    ) == (
        True,
        False,
    )
