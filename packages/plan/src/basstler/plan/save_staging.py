"""
Prepare a plan's save in a checkout of the notes branch, ready to commit.

Usage:
    "${BASSTLER_PYTHON}" -m basstler.plan.save_staging <plan-id> --read DIRECTORY
        --session DIRECTORY --notes-checkout DIRECTORY --origin-url URL
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

from cyclopts import App, Parameter

from basstler.exit_codes import CommandFailure, ExitCode, ManifestToolsExitCode
from basstler.github.pull_request_source import (
    GitHubPullRequestSource,
    PullRequestSource,
)
from basstler.locations import ProjectLocation
from basstler.plan.deferred_dependencies import DeferredDependencyReport
from basstler.plan.dependencies import PlanDirectory
from basstler.plan.manifest_tools import BranchIndex, PlanManifest
from basstler.plan.merge import PlanMerge, PlanVersion
from basstler.plan.merged_items.plan_items import MergedItems
from basstler.plan.model import PlanDocument
from basstler.plan.size_limits import PlanFiles, StagedPlan
from basstler.plan.structure import Plan
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its command prints through.
"""

# %% preparing a save


@dataclass(frozen=True, kw_only=True)
class PlanSave:
    """
    One save of a session's edit of a plan into a checkout of the notes branch.
    """

    plan_identifier: str
    """
    The id of the plan being saved.
    """

    read: Path
    """
    The plan's directory as the session read it.
    """

    session: Path
    """
    The plan's directory as the session wrote it.
    """

    notes_checkout: Path
    """
    The checkout of the notes branch the plan is saved into.
    """

    origin_url: str
    """
    The URL of the saving checkout's ``origin``; a plan for another repository is
    refused.
    """

    pull_request_source: PullRequestSource
    """
    Where the plan's pull requests are read from, to record the merged ones done.
    """

    @property
    def plans_directory(self) -> Path:
        """
        The directory of :attr:`notes_checkout` holding every plan.
        """
        return self.notes_checkout / ProjectLocation.PLANS

    @property
    def destination(self) -> PlanFiles:
        """
        Where in :attr:`notes_checkout` the plan is saved.
        """
        return PlanFiles(
            self.notes_checkout
            / PlanDocument.MANIFEST.path_within_notes_branch(self.plan_identifier),
            self.notes_checkout
            / PlanDocument.ROADMAP.path_within_notes_branch(self.plan_identifier),
        )

    def stage(self) -> StagedPlan:
        """
        Merge the session's edit onto the plan in :attr:`notes_checkout`, record its
        merged items done, check it and write it there without its landed items, then
        rewrite the branch index.

        :raises CommandFailure: If the edit cannot be merged, or the merged plan breaks
            a rule or a size limit; :attr:`notes_checkout` is then left unchanged.
        :return: Whether the plan was written or, every item having landed, removed.
        """
        with TemporaryDirectory() as merged_directory:
            merged = PlanFiles(
                Path(merged_directory) / PlanDocument.MANIFEST,
                Path(merged_directory) / PlanDocument.ROADMAP,
            )
            self.merge_into(Path(merged_directory))
            self.record_merged_items(merged.manifest)
            self.validate(merged.manifest)
            staged = merged.stage(self.destination)
        self.rewrite_branch_index()
        return staged

    def merge_into(self, directory: Path) -> None:
        """
        Write the session's edit, merged onto the plan as :attr:`notes_checkout` holds
        it, into *directory*.

        :param directory: The plan directory to write.
        :raises CommandFailure: If another writer changed what the session changed.
        """
        PlanMerge(
            read=PlanVersion.from_directory(self.read),
            session=PlanVersion.from_directory(self.session),
            latest=PlanVersion.from_directory(
                self.plans_directory / self.plan_identifier
            ),
        ).merged().write(directory)

    def record_merged_items(self, manifest: Path) -> None:
        """
        Record the items of *manifest* done whose pull requests merged; a failed read
        is warned about and records none.

        :param manifest: The ``plan.yaml`` to record them in.
        """
        recording = MergedItems.record(manifest, self.pull_request_source)
        if recording != ManifestToolsExitCode.SUCCESS:
            logger.warning(
                "Saving without recording merged items; the save records them once "
                "GitHub can be read."
            )

    def validate(self, manifest: Path) -> None:
        """
        :param manifest: The ``plan.yaml`` to check, against the plans in
            :attr:`notes_checkout` and the repository :attr:`origin_url` names.
        :raises PlanValidationError: If it breaks a rule a plan page is built under.
        """
        checked = PlanManifest(manifest)
        checked.validate(
            PlanDirectory(self.plans_directory),
            PlanManifest.checkout_repository(self.origin_url),
            checked.saved_item_identifiers(self.plans_directory),
        )

    @property
    def deferred_dependency_report(self) -> DeferredDependencyReport:
        """
        The items the saved plan leaves depending on a deferred item, read from
        :attr:`notes_checkout` once the plan is staged there.
        """
        return DeferredDependencyReport(
            Plan.from_mapping(PlanManifest(self.destination.manifest).content),
            PlanDirectory(self.plans_directory),
        )

    def rewrite_branch_index(self) -> None:
        """
        Rewrite the branch index of :attr:`notes_checkout` from the plans it holds.
        """
        branch_index = self.notes_checkout / ProjectLocation.PLAN_BRANCH_INDEX
        branch_index.parent.mkdir(parents=True, exist_ok=True)
        TextFile(branch_index).write(
            BranchIndex(
                self.notes_checkout, ProjectLocation.PLANS, PlanDocument.MANIFEST
            ).render()
        )


# %% the command line


class PlanSaveOption(StrEnum):
    """
    The options this module's command line takes.
    """

    READ = "--read"
    """
    The plan's directory as the session read it.
    """

    SESSION = "--session"
    """
    The plan's directory as the session wrote it.
    """

    NOTES_CHECKOUT = "--notes-checkout"
    """
    The checkout of the notes branch to save into.
    """

    ORIGIN_URL = "--origin-url"
    """
    The URL of the saving checkout's ``origin``.
    """


app = App(name="basstler.plan.save_staging", help=__doc__)
"""
The command, which prepares one plan's save.
"""


@app.default
def stage_plan_save(
    plan_identifier: str,
    /,
    *,
    read: Annotated[Path, Parameter(name=PlanSaveOption.READ)],
    session: Annotated[Path, Parameter(name=PlanSaveOption.SESSION)],
    notes_checkout: Annotated[Path, Parameter(name=PlanSaveOption.NOTES_CHECKOUT)],
    origin_url: Annotated[str, Parameter(name=PlanSaveOption.ORIGIN_URL)],
) -> ManifestToolsExitCode:
    """
    Prepare the save of a plan in a checkout of the notes branch, reading its merged
    items from GitHub, and print the items it leaves depending on a deferred item.

    :param plan_identifier: The id of the plan being saved.
    :param read: The plan's directory as the session read it.
    :param session: The plan's directory as the session wrote it.
    :param notes_checkout: The checkout of the notes branch to save into.
    :param origin_url: The URL of the saving checkout's ``origin``.
    """
    save = PlanSave(
        plan_identifier=plan_identifier,
        read=read,
        session=session,
        notes_checkout=notes_checkout,
        origin_url=origin_url,
        pull_request_source=GitHubPullRequestSource.from_environment(
            reads_check_states=False
        ),
    )
    if save.stage() is StagedPlan.REMOVED:
        return ManifestToolsExitCode.SUCCESS
    report = save.deferred_dependency_report
    if report.deferred_dependencies:
        logger.info(report.text)
    return ManifestToolsExitCode.SUCCESS


def main() -> ExitCode:
    """
    Run the command, ending with the status a refusal carries.

    :return: The process exit code.
    """
    try:
        return app(sys.argv[1:], result_action="return_value")
    except CommandFailure as error:
        logger.error(f"{error}")
        return error.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
