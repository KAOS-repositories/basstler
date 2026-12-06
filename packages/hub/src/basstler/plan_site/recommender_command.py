"""
The ``basstler recommender`` commands: checking the owner's priority policy and the plans
against it.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml
from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.github.repository import GitHubAddress, Repository
from basstler.github.repository_option import RepositoryOption
from basstler.plan.dependencies import PlanDirectory
from basstler.plan.exceptions import UnknownManifestValue
from basstler.plan.structure import Plan
from basstler.plan.validation import PlanValidator
from basstler.plan_site.__main__ import HubSite, PlanSource
from basstler.plan_site.exceptions import NoRegistryNamed, RegistryFileMissing
from basstler.plan_site.hub import NotesBranch, PlanHub
from basstler.plan_site.local_commands import ServeSettings
from basstler.plan_site.locations import SiteProjectLocation
from basstler.recommender.locations import RecommenderProjectLocation
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.standard_streams import StandardStreamHandler
from basstler.text_file import TextFile

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""

# %% exit statuses


class RecommenderExitCode(ExitCode):
    """
    What a ``basstler recommender`` command's exit status tells its caller.
    """

    SUCCESS = 0
    """
    The command did what it was asked.
    """

    UNDECLARED_FOCUS = 1
    """
    A plan or an item serves a focus area the policy does not declare.
    """


# %% a hub's policy


@dataclass(frozen=True)
class HubPriorityPolicy:
    """
    The priority policy the plans of one plan hub's repositories are ranked by.
    """

    hub: PlanHub
    """
    The hub file naming the repositories whose plans the policy ranks.
    """

    policy: PriorityPolicy
    """
    The policy kept beside the hub file.
    """

    @classmethod
    def from_registry(
        cls, registry: Repository | None, remote_root: str = GitHubAddress.WEB
    ) -> HubPriorityPolicy:
        """
        :param registry: The repository whose notes hold the policy and the hub file,
            ``None`` for the one the notes of the working directory's checkout name.
        :param remote_root: Where repositories are fetched from, as
            :meth:`Repository.clone_url_under` takes it.
        :raises NoRegistryNamed: If none is given and that checkout's notes name none.
        :raises RegistryUnreadableError: If the registry's notes branch cannot be
            fetched.
        :raises RegistryFileMissing: If the registry's notes lack either file.
        :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
        :return: The registry's policy beside its hub file.
        """
        registry = registry or ServeSettings.registry_of_checkout(Path.cwd())
        if registry is None:
            raise NoRegistryNamed(Path.cwd())
        policy = HubSite.read_priority_policy(registry, remote_root)
        if policy is None:
            raise RegistryFileMissing(
                registry, RecommenderProjectLocation.PRIORITY_POLICY
            )
        hub = PlanHub.from_registry(registry, remote_root)
        if hub is None:
            raise RegistryFileMissing(registry, SiteProjectLocation.PLAN_HUB)
        return cls(hub, policy)

    def undeclared_focus_for_hub_plans(
        self, remote_root: str = GitHubAddress.WEB
    ) -> dict[str, tuple[UnknownManifestValue, ...]]:
        """
        :param remote_root: Where repositories are fetched from.
        :raises PlansCheckoutFailedError: If a repository's plans cannot be written out.
        :return: For each valid plan of the hub's repositories that serves an area the
            policy does not declare, by ``<owner>/<repository>/<plan>``, each such
            ``focus``. A repository whose notes cannot be fetched is left out.
        """
        with tempfile.TemporaryDirectory() as scratch:
            fetched = [
                NotesBranch.fetch(
                    Repository.parse(listed),
                    self.hub.notes_branch,
                    remote_root,
                    Path(scratch) / str(position),
                )
                for position, listed in enumerate(self.hub.repositories)
            ]
            return {
                plan_path: found
                for notes in fetched
                if notes is not None
                for plan_path, found in self.undeclared_focus_for_notes_branch_plans(
                    notes
                ).items()
            }

    def undeclared_focus_for_notes_branch_plans(
        self, notes: NotesBranch
    ) -> dict[str, tuple[UnknownManifestValue, ...]]:
        """
        :param notes: One repository's fetched notes branch.
        :raises PlansCheckoutFailedError: If its plans cannot be written out.
        :return: As :meth:`undeclared_focus_for_hub_plans`, for that repository's plans.
        """
        plans_directory = notes.check_out_plans()
        plan_directory = PlanDirectory(plans_directory)
        undeclared: dict[str, tuple[UnknownManifestValue, ...]] = {}
        for source in PlanSource.every_plan_in(plans_directory):
            plan_path = f"{notes.repository}/{source.directory_name}"
            if PlanValidator(source.manifest, plan_directory).problems:
                logger.warning(f"{plan_path} is not checked: it is not valid.")
                continue
            found = self.policy.undeclared_focus_of(Plan.from_mapping(source.manifest))
            if found:
                undeclared[plan_path] = found
        return undeclared


# %% reporting


def report_undeclared_focus(
    undeclared_by_plan: dict[str, tuple[UnknownManifestValue, ...]],
    policy: PriorityPolicy,
) -> RecommenderExitCode:
    """
    Print each ``focus`` a policy does not declare, and how to correct one.

    :param undeclared_by_plan: Each such ``focus``, by the plan holding it.
    :param policy: The policy they were checked against.
    :return: Whether any plan holds one.
    """
    if not undeclared_by_plan:
        return RecommenderExitCode.SUCCESS
    for plan_path, found in undeclared_by_plan.items():
        for focus in found:
            logger.error(f"{plan_path}: {focus.error_message()}")
    declared = ", ".join(policy.focus_area_names) or "none so far"
    logger.error(
        f"Name one of the policy's focus areas ({declared}), or declare the area in "
        f"focus_areas of {RecommenderProjectLocation.PRIORITY_POLICY.name}."
    )
    return RecommenderExitCode.UNDECLARED_FOCUS


# %% the commands

recommender_app = App(
    name="recommender",
    help="Rank what to work on next by the owner's priority policy.",
)
"""
The ``recommender`` command group.
"""


@recommender_app.command(name="show-policy")
def show_policy(
    registry: RepositoryOption = None, remote_root: str = GitHubAddress.WEB.value
) -> RecommenderExitCode:
    """
    Print the priority policy the registry's notes hold, once it reads as valid.

    :param registry: The repository whose notes hold the policy and the hub file, by
        default the registry the checkout's notes name.
    :param remote_root: Where repositories are fetched from: GitHub, or a directory
        standing in for it.
    :raises NoRegistryNamed: If no registry is given and the checkout's notes name none.
    :raises RegistryFileMissing: If the registry's notes lack the policy or the hub file.
    :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
    """
    hub_policy = HubPriorityPolicy.from_registry(registry, remote_root)
    logger.info(hub_policy.policy.render().rstrip("\n"))
    return RecommenderExitCode.SUCCESS


@recommender_app.command(name="check-focus")
def check_focus(
    registry: RepositoryOption = None, remote_root: str = GitHubAddress.WEB.value
) -> RecommenderExitCode:
    """
    Name every plan and item, across the hub's repositories, whose ``focus`` is an area
    the registry's priority policy does not declare.

    :param registry: The repository whose notes hold the policy and the hub file, by
        default the registry the checkout's notes name.
    :param remote_root: Where repositories are fetched from: GitHub, or a directory
        standing in for it.
    :raises NoRegistryNamed: If no registry is given and the checkout's notes name none.
    :raises RegistryFileMissing: If the registry's notes lack the policy or the hub file.
    :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
    """
    hub_policy = HubPriorityPolicy.from_registry(registry, remote_root)
    return report_undeclared_focus(
        hub_policy.undeclared_focus_for_hub_plans(remote_root), hub_policy.policy
    )


@recommender_app.command(name="check-plan-focus")
def check_plan_focus(manifest: Path, policy: Path) -> RecommenderExitCode:
    """
    Name every ``focus`` of one valid plan, and of its items, that a priority policy
    file does not declare.

    :param manifest: The plan's ``plan.yaml``.
    :param policy: The priority policy file to check the plan against.
    :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
    """
    priority_policy = PriorityPolicy.from_yaml(TextFile(policy).read())
    plan = Plan.from_mapping(yaml.safe_load(TextFile(manifest).read()))
    undeclared = priority_policy.undeclared_focus_of(plan)
    return report_undeclared_focus(
        {plan.id: undeclared} if undeclared else {}, priority_policy
    )


if __name__ == "__main__":
    recommender_app()
