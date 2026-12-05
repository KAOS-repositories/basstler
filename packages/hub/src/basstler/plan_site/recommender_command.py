"""
The ``basstler recommender`` commands: checking the owner's priority policy and the plans
against it.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.github.repository import GitHubAddress, Repository
from basstler.github.repository_option import RepositoryOption
from basstler.plan.dependencies import PlanDirectory
from basstler.plan.exceptions import UnknownManifestValue
from basstler.plan.structure import Plan
from basstler.plan.validation import PlanValidator
from basstler.plan_site.__main__ import PlanSource
from basstler.plan_site.exceptions import NoRegistryNamed, RegistryFileMissing
from basstler.plan_site.hub import NotesBranch, PlanHub
from basstler.plan_site.local_commands import ServeSettings
from basstler.plan_site.locations import SiteProjectLocation
from basstler.recommender.locations import RecommenderProjectLocation
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.standard_streams import StandardStreamHandler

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

    @staticmethod
    def registry_or_the_checkouts(registry: Repository | None) -> Repository:
        """
        :param registry: The repository a command was given, ``None`` for none.
        :raises NoRegistryNamed: If none was given and the notes of the checkout in the
            working directory name none.
        :return: The given registry, else the one that checkout's notes name.
        """
        registry = registry or ServeSettings.registry_of_checkout(Path.cwd())
        if registry is None:
            raise NoRegistryNamed(Path.cwd())
        return registry

    @staticmethod
    def read_policy(
        registry: Repository, remote_root: str = GitHubAddress.WEB
    ) -> PriorityPolicy:
        """
        :param registry: The repository whose notes hold the policy.
        :param remote_root: Where repositories are fetched from, as
            :meth:`Repository.clone_url_under` takes it.
        :raises RegistryUnreadableError: If the registry's notes branch cannot be
            fetched.
        :raises RegistryFileMissing: If the registry's notes hold no policy.
        :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
        :return: The policy the registry's notes hold.
        """
        text = NotesBranch.read_registry_file(
            registry, RecommenderProjectLocation.PRIORITY_POLICY, remote_root
        )
        if text is None:
            raise RegistryFileMissing(
                registry, RecommenderProjectLocation.PRIORITY_POLICY
            )
        return PriorityPolicy.from_yaml(text)

    @classmethod
    def from_registry(
        cls, registry: Repository, remote_root: str = GitHubAddress.WEB
    ) -> HubPriorityPolicy:
        """
        :param registry: The repository whose notes hold the policy and the hub file.
        :param remote_root: Where repositories are fetched from.
        :raises RegistryFileMissing: If the registry's notes lack either file.
        :return: The registry's policy beside its hub file; otherwise as
            :meth:`read_policy`.
        """
        policy = cls.read_policy(registry, remote_root)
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

    :param registry: The repository whose notes hold the policy, by default the
        registry the checkout's notes name.
    :param remote_root: Where repositories are fetched from: GitHub, or a directory
        standing in for it.
    :raises NoRegistryNamed: If no registry is given and the checkout's notes name none.
    :raises RegistryFileMissing: If the registry's notes hold no policy.
    :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
    """
    policy = HubPriorityPolicy.read_policy(
        HubPriorityPolicy.registry_or_the_checkouts(registry), remote_root
    )
    logger.info(policy.render().rstrip("\n"))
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
    hub_policy = HubPriorityPolicy.from_registry(
        HubPriorityPolicy.registry_or_the_checkouts(registry), remote_root
    )
    undeclared = hub_policy.undeclared_focus_for_hub_plans(remote_root)
    if not undeclared:
        return RecommenderExitCode.SUCCESS
    for plan_path, found in undeclared.items():
        for focus in found:
            logger.error(f"{plan_path}: {focus.error_message()}")
    declared = ", ".join(hub_policy.policy.focus_area_names) or "none so far"
    logger.error(
        f"Name one of the policy's focus areas ({declared}), or declare the area in "
        f"focus_areas of {RecommenderProjectLocation.PRIORITY_POLICY.name}."
    )
    return RecommenderExitCode.UNDECLARED_FOCUS
