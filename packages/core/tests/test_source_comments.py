"""
Tests that a source's comments are read and told apart by who reads them.
"""

from __future__ import annotations

import pytest

from basstler.source_comments import CommentKind, SourceComment, ToolDirective
from basstler.text_file import TextFile
from basstler_testing.constants.paths import SourceCommentSnippet

# %% helpers


def comments_with_their_lines() -> list[tuple[str, str, SourceComment]]:
    """
    :return: Each comment of the snippet with the source text of its first and last
        lines.
    """
    source = TextFile(SourceCommentSnippet.COMMENTS_OF_EACH_KIND).read()
    lines = source.splitlines()
    return [
        (
            lines[comment.first_line - 1].strip(),
            lines[comment.last_line - 1].strip(),
            comment,
        )
        for comment in SourceComment.read_all(source)
    ]


# %% reading comments


def test_each_comment_is_told_by_who_reads_it():
    """
    Each comment's first line is listed beside its kind.
    """
    kinds = [(first, comment.kind) for first, _, comment in comments_with_their_lines()]

    assert kinds == [
        ("# %% labelling", CommentKind.SECTION_HEADER),
        ("# checks the parcel", CommentKind.PROSE),
        ("# pragma: no cover", CommentKind.TOOL_DIRECTIVE),
        ("return parcel.upper()  # in capitals", CommentKind.PROSE),
    ]


def test_consecutive_lines_of_prose_are_one_comment():
    """
    Two lines of prose standing on their own are one comment spanning both, its words
    joined.
    """
    prose = [
        (first, last, comment.text)
        for first, last, comment in comments_with_their_lines()
        if comment.kind is CommentKind.PROSE and not comment.ends_code
    ]

    assert prose == [
        ("# checks the parcel", "# has a name", "checks the parcel has a name")
    ]


def test_a_comment_after_code_on_its_line_ends_that_code():
    """
    Each comment's first line is listed beside whether it follows code on that line.
    """
    ends_code = [
        (first, comment.ends_code) for first, _, comment in comments_with_their_lines()
    ]

    assert ends_code == [
        ("# %% labelling", False),
        ("# checks the parcel", False),
        ("# pragma: no cover", False),
        ("return parcel.upper()  # in capitals", True),
    ]


@pytest.mark.parametrize(
    ("comment", "is_for_a_tool"),
    [
        (f"# {ToolDirective.LINT_SUPPRESSION}: E501", True),
        (f"#{ToolDirective.TYPE_COMMENT} ignore", True),
        (f"# {ToolDirective.INTERPRETER}/usr/bin/env", True),
        ("# the noqa rule explained", False),
        ("a line without a comment marker", False),
    ],
)
def test_a_comment_addressed_to_a_tool_is_told_from_one_for_a_reader(
    comment: str, is_for_a_tool: bool
):
    """
    Each comment is listed beside whether a tool reads it.
    """
    assert (SourceComment.tool_directive.match(comment) is not None) is is_for_a_tool
