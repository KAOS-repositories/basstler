"""
One plan read off the freshly fetched notes branch and validated, with every other plan
checked out beside it.
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from basstler.plan.dependencies import PlanDirectory
from basstler.plan.item_bootstrap.documents import PlanDocuments, ProjectCheckout
from basstler.plan.model import PlanManifest
from basstler.plan.structure import Plan
from basstler.plan.validation import PlanValidator

# %% the checked-out plan


@dataclass(frozen=True)
class CheckedOutPlan:
    """
    A validated plan, readable as its manifest and as its structure, and the plans its
    cross-plan references resolve against.
    """

    documents: PlanDocuments
    """
    The plan's documents as the notes branch holds them.
    """

    manifest: PlanManifest
    """
    The plan's manifest, every key kept.
    """

    plan: Plan
    """
    The plan's waves, tracks and items.
    """

    plan_directory: PlanDirectory
    """
    Every plan of the notes branch, checked out to a scratch directory.
    """

    @classmethod
    @contextmanager
    def open(cls, project_root: Path, plan_identifier: str) -> Iterator[CheckedOutPlan]:
        """
        Fetch the notes branch, check every plan out and validate the one asked for.

        :param project_root: The repository whose notes branch holds the plan.
        :param plan_identifier: The plan's id.
        :raises UnknownPlanError: If the notes branch has no such plan.
        :raises PlanValidationError: If the manifest breaks a rule.
        :return: The plan, whose :attr:`plan_directory` lasts until the context exits.
        """
        documents = PlanDocuments.load(plan_identifier, project_root)
        manifest = PlanManifest(documents.manifest)
        with tempfile.TemporaryDirectory() as scratch:
            plan_directory = ProjectCheckout(project_root).check_out_manifests(
                Path(scratch)
            )
            PlanValidator(manifest.content, plan_directory).validate()
            yield cls(
                documents=documents,
                manifest=manifest,
                plan=Plan.from_mapping(manifest.content),
                plan_directory=plan_directory,
            )
