"""
The comments a maintenance pass posts on the fork pull requests it handles.
"""

from __future__ import annotations

from typing import Annotated

from basstler.class_property import classproperty
from basstler.github.constants import MaintenanceText
from basstler.github.post import GitHubPost, PostSection

# %% handing a branch back to its owner


class MaintenanceHandBackPost(GitHubPost):
    """
    The comment telling a branch's owner why the pass left their branch alone and what
    they do about it.
    """

    addressed_to: Annotated[str, PostSection("Addressed to")]
    """
    The session the pull request's description names, or a note that it names none.
    """

    needs_resolution: Annotated[
        str, PostSection(MaintenanceText.NEEDS_RESOLUTION_TITLE)
    ]
    """
    What the pass found, in a sentence.
    """

    what_to_do: Annotated[str, PostSection("What to do")]
    """
    How the owner resolves it, and what the pass does with the branch meanwhile.
    """

    conflicting_files: Annotated[str | None, PostSection("Conflicting files")] = None
    """
    The files that conflicted, as a list; ``None`` when nothing conflicted.
    """

    @classproperty
    def kind(cls) -> str:
        return "maintenance-hand-back"


# %% closing a pull request whose work landed


class LandedClosingPost(GitHubPost):
    """
    The comment a pull request is closed with because its work landed upstream.
    """

    closed_as_landed: Annotated[str, PostSection("Closed as landed")]
    """
    Which branch landed in which base, and why GitHub did not close it.
    """

    @classproperty
    def kind(cls) -> str:
        return "maintenance-landed-closing"
