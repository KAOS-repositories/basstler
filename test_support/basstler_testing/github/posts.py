"""
Posts the tests write on GitHub, declared for the section shapes a post can have.
"""

from __future__ import annotations

from typing import Annotated

from basstler.class_property import classproperty
from basstler.github.post import GitHubPost, PostSection

# %% a post with a required and an optional section


class SummaryAndDetailsPost(GitHubPost):
    """
    A post with one section it always holds and one it may leave out.
    """

    summary: Annotated[str, PostSection("Summary")]
    """
    The section every post holds.
    """

    details: Annotated[str | None, PostSection("Details")] = None
    """
    The section a post may leave out.
    """

    @classproperty
    def kind(cls) -> str:
        return "summary-and-details"


# %% a post of another kind


class OtherKindPost(GitHubPost):
    """
    A post of another kind with the same section as :class:`SummaryAndDetailsPost`.
    """

    summary: Annotated[str, PostSection("Summary")]
    """
    The section the two kinds share.
    """

    @classproperty
    def kind(cls) -> str:
        return "other-kind"
