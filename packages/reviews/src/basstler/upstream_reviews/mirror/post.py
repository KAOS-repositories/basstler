"""
The comment the mirror keeps on a fork pull request: its upstream pull request's checks
and unresolved review threads, as last read.
"""

from __future__ import annotations

from typing import Annotated

from basstler.github.post import GitHubPost, PostSection

# %% the comment


class UpstreamReviewsPost(GitHubPost):
    """
    The upstream review of a fork pull request, mirrored onto it.
    """

    mirrored: Annotated[str, PostSection("Mirrored")]
    """
    Which run read the upstream, and at which commit of the fork branch.
    """

    report: Annotated[str, PostSection("Report")]
    """
    The upstream pull request's checks, failure logs, reviews and unresolved threads.
    """
