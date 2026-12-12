"""
Propose removing the plan site merge workflow an earlier release put on the notes
repository's default branch, and print the step left to the user.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.plan_site.merge_workflow_removal
"""

from __future__ import annotations

from cyclopts import App

from basstler.exit_codes import StackExitCode
from basstler.plan_site.build_start import recorded_site
from basstler.plan_site.publication import clone_publication
from basstler.standard_streams import StandardStreamHandler
from basstler.upstream_reviews.action.branch import BasstlerSource

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

app = App(help=__doc__)
"""
The command, which takes no arguments.
"""


@app.default
def remove_merge_workflow() -> StackExitCode:
    """
    Print the step left to the user once the merge workflow's removal is proposed, and
    nothing when the default branch holds no merge workflow or no plan site lists this
    repository.

    :return: :attr:`StackExitCode.SUCCESS`, also when a step is left: the line printed
        is the answer.
    """
    site = recorded_site()
    if site is None:
        return StackExitCode.SUCCESS
    step = clone_publication(
        BasstlerSource.LATEST_RELEASE.value, site.repository.full_name
    ).remove_merge_workflow()
    if step is None:
        return StackExitCode.SUCCESS
    logger.info(
        "The plan site's merge workflow on the default branch is no longer needed, and "
        "GitHub blocks its trigger on public repositories, so it fails to start on every "
        f"pull request. Its removal is proposed:\n{step.render()}"
    )
    return StackExitCode.SUCCESS


if __name__ == "__main__":
    app()
