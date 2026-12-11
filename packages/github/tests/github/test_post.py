"""
Tests for the posts basstler writes on GitHub: rendered from their sections and read
back from what they rendered.
"""

from __future__ import annotations

import pydantic
import pytest

from basstler.github.exceptions import PostKindMismatch, BodyIsNotAKnownTemplate
from basstler.github.issue import IssueComment, NewIssue
from basstler.github.repository import Repository

from basstler_testing.github.posts import OtherKindPost, SummaryAndDetailsPost

REPOSITORY = Repository("example-owner", "example-repo")

# %% the post read and written

FULL_POST = SummaryAndDetailsPost(
    summary="The tests failed.", details="- `unit`\n\n### Not a section\n- `lint`"
)
"""
A post holding both sections, whose details hold a heading the post does not declare.
"""

# %% rendering


def test_a_post_opens_with_its_marker_then_each_section_under_its_heading():
    """
    A post renders its marker, then each section's heading over its text.
    """
    sections = SummaryAndDetailsPost.sections
    assert FULL_POST.markdown == (
        f"{SummaryAndDetailsPost.marker}\n\n"
        f"{sections['summary'].heading}\n\n{FULL_POST.summary}\n\n"
        f"{sections['details'].heading}\n\n{FULL_POST.details}\n"
    )


def test_a_section_the_post_leaves_out_is_not_rendered():
    """
    A section left out has no heading in the post.
    """
    post = SummaryAndDetailsPost(summary="The tests passed.")

    assert post.markdown == (
        f"{SummaryAndDetailsPost.marker}\n\n"
        f"{SummaryAndDetailsPost.sections['summary'].heading}\n\n{post.summary}\n"
    )


# %% the marker


def test_a_posts_kind_is_its_class_name_before_post_in_hyphenated_words():
    """
    The marker names the post by its class name, so no class declares its kind.
    """
    assert SummaryAndDetailsPost.kind == "summary-and-details"


# %% reading back


@pytest.mark.parametrize(
    "post", [FULL_POST, SummaryAndDetailsPost(summary="The tests passed.")]
)
def test_a_post_reads_back_from_its_markdown(post: SummaryAndDetailsPost):
    """
    Reading a post's Markdown gives the post back, with or without its optional section.
    """
    assert SummaryAndDetailsPost.from_markdown(post.markdown) == post


def test_a_post_of_another_kind_is_refused():
    """
    A body opening with another kind's marker is not read as this kind.
    """
    other = OtherKindPost(summary=FULL_POST.summary)

    with pytest.raises(PostKindMismatch):
        SummaryAndDetailsPost.from_markdown(other.markdown)


def test_a_post_missing_a_required_section_is_refused():
    """
    A body without a section the post must hold is refused.
    """
    with pytest.raises(pydantic.ValidationError):
        SummaryAndDetailsPost.from_markdown(SummaryAndDetailsPost.marker)


@pytest.mark.parametrize(
    ("body", "is_of_kind"),
    [
        (FULL_POST.markdown, True),
        (OtherKindPost(summary=FULL_POST.summary).markdown, False),
        (f"Quoting it: {SummaryAndDetailsPost.marker}", False),
        ("", False),
    ],
    ids=["this kind", "another kind", "marker not opening the body", "empty"],
)
def test_a_body_is_of_a_kind_when_it_opens_with_the_kind_s_marker(
    body: str, is_of_kind: bool
):
    assert SummaryAndDetailsPost.opens_with_marker(body) is is_of_kind


# %% the writes that post them


def test_a_comment_sends_its_post_as_markdown():
    """
    A comment sends its post's Markdown as its body.
    """
    comment = IssueComment(REPOSITORY, 1, FULL_POST)

    assert comment.to_json() == {"body": FULL_POST.markdown}


@pytest.mark.parametrize(
    "write",
    [
        lambda body: IssueComment(REPOSITORY, 1, body),
        lambda body: NewIssue(REPOSITORY, "a title", body, []),
    ],
    ids=["comment", "issue"],
)
def test_a_body_that_is_not_a_post_is_refused(write):
    """
    An issue or comment given its body as text is refused.
    """
    with pytest.raises(BodyIsNotAKnownTemplate):
        write(FULL_POST.markdown)
