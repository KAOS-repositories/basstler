"""
Tests for the structural change proposal: the edits it names, rendered on a tracking
issue and read back from the comment GitHub stores.
"""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from basstler.github.exceptions import SectionIsNotACodeBlock
from basstler.plan.model_alias import ModelAlias
from basstler.plan.structural_change import (
    AnyPlanEdit,
    DependenciesRewired,
    ItemAdded,
    ItemMoved,
    ItemRemoved,
    ItemRescoped,
    StructuralChangeProposalPost,
)
from basstler.text_file import TextFile

from basstler_testing.constants.paths import StructuralChangeProposalSnippet

# %% a proposal making one edit of every kind

PROPOSAL = StructuralChangeProposalPost(
    reason=(
        "Thread replies need their own template before intake can read them,"
        " so they become an item."
    ),
    edits=(
        ItemAdded(
            item="thread-templates",
            title="Every review-thread reply is a template",
            track="templates",
            recommended_model=ModelAlias.SONNET,
            depends_on=("github-post-templates",),
        ),
        ItemRemoved(item="old-experiment"),
        ItemMoved(item="feedback-intake", track="intake", plan="experiments"),
        ItemRescoped(
            item="proposal-template",
            title="A structural change proposal names each edit",
            notes="Parses back from a comment.",
        ),
        DependenciesRewired(
            item="feedback-intake",
            depends_on=("proposal-template", "thread-templates"),
        ),
    ),
)
"""
The proposal :attr:`StructuralChangeProposalSnippet.POSTED` holds.
"""

# %% reading back


def test_a_posted_proposal_reads_as_the_edits_it_lists():
    """
    A proposal as GitHub stores its comment reads back as each edit it names, in order.
    """
    posted = TextFile(StructuralChangeProposalSnippet.POSTED).read()

    assert StructuralChangeProposalPost.from_markdown(posted) == PROPOSAL


def test_a_proposal_reads_back_from_its_markdown():
    """
    Reading a proposal's Markdown gives the proposal back.
    """
    assert StructuralChangeProposalPost.from_markdown(PROPOSAL.markdown) == PROPOSAL


@pytest.mark.parametrize(
    "edit",
    [
        ItemRemoved(item="old-experiment"),
        ItemMoved(item="feedback-intake", track="intake"),
        ItemRescoped(item="proposal-template", title="Names each edit"),
    ],
    ids=["removed", "moved within the plan", "rescoped keeping its notes"],
)
def test_an_edit_leaving_out_what_it_does_not_change_reads_back(edit):
    """
    An edit reads back with the optional fields it leaves out still left out.
    """
    proposal = StructuralChangeProposalPost(reason="One edit.", edits=(edit,))

    assert StructuralChangeProposalPost.from_markdown(proposal.markdown) == proposal


def test_plan_edits_written_as_prose_are_refused():
    """
    Edits written by hand instead of in the section's code block are not read.
    """
    prose = TextFile(StructuralChangeProposalSnippet.PROSE_EDITS).read()

    with pytest.raises(SectionIsNotACodeBlock):
        StructuralChangeProposalPost.from_markdown(prose)


def test_plan_edits_split_over_two_code_blocks_are_refused():
    """
    Edits split over two code blocks are not read as one block.
    """
    split = TextFile(StructuralChangeProposalSnippet.TWO_CODE_BLOCKS).read()

    with pytest.raises(SectionIsNotACodeBlock):
        StructuralChangeProposalPost.from_markdown(split)


def test_an_edit_holding_a_key_no_edit_reads_is_refused():
    """
    An edit naming a key its kind does not read is refused instead of losing the key.
    """
    misspelled = TextFile(StructuralChangeProposalSnippet.UNKNOWN_KEY).read()

    with pytest.raises(ValidationError):
        StructuralChangeProposalPost.from_markdown(misspelled)


# %% rendering


def test_a_proposal_renders_its_edits_as_a_yaml_code_block():
    """
    A proposal posts its reason, then its edits as the YAML code block a session parses.
    """
    assert PROPOSAL.markdown == TextFile(StructuralChangeProposalSnippet.POSTED).read()


def test_a_proposal_dumped_as_python_keeps_its_edits_as_data():
    """
    A proposal dumped as Python objects holds its edits as data, not as Markdown.
    """
    dumped = TypeAdapter(StructuralChangeProposalPost).dump_python(PROPOSAL)

    assert dumped["edits"] == TypeAdapter(tuple[AnyPlanEdit, ...]).dump_python(
        PROPOSAL.edits
    )
