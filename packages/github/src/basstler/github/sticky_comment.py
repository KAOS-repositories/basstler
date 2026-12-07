"""
The one comment of a post kind on an issue or pull request, edited in place each time it
is posted again.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.github.client import GitHubClient, GitHubReader
from basstler.github.issue import (
    IssueComment,
    IssueCommentEdit,
    ListedIssueComment,
)
from basstler.github.post import GitHubPost
from basstler.github.repository import IssueReference

# %% the comment


@dataclass(frozen=True)
class StickyComment[PostType: GitHubPost]:
    """
    The comment of one post kind on an issue or pull request, which posting again edits
    rather than adding another.
    """

    issue: IssueReference
    """
    The issue or pull request the comment is on.
    """

    post_type: type[PostType]
    """
    The kind of post the comment holds.
    """

    def find(self, github: GitHubReader) -> ListedIssueComment | None:
        """
        :param github: What lists the comments.
        :return: The oldest comment holding a post of :attr:`post_type`, ``None`` when
            none does.
        """
        comments = (
            ListedIssueComment.from_json(entry)
            for entry in github.get_entries(
                self.issue.repository.issue_comments_path(self.issue.number)
            )
        )
        return next(
            (
                comment
                for comment in comments
                if self.post_type.opens_with_marker(comment.body)
            ),
            None,
        )

    def publish(self, github: GitHubClient, post: PostType) -> None:
        """
        Edit the comment to hold *post*, or post it when there is none yet.

        :param github: What lists, posts and edits the comments.
        :param post: The comment's body.
        :raises GitHubRequestFailed: If GitHub refuses the read or the write.
        """
        found = self.find(github)
        if found is None:
            github.send(IssueComment(self.issue.repository, self.issue.number, post))
            return
        github.send(IssueCommentEdit(self.issue.repository, found.identifier, post))
