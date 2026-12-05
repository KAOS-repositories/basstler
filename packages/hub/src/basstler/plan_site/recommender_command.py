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
from basstler.plan_site.hub import NotesBranch, PlanHub
from basstler.plan_site.local_commands import ServeSettings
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

    NO_REGISTRY = 1
    """
    No registry was given and the checkout's notes name none.
    """

    NO_POLICY = 2
    """
    The registry's notes hold no priority policy.
    """

    UNDECLARED_FOCUS = 3
    """
    A plan or an item serves a focus area the policy does not declare.
    """

    NO_HUB = 4
    """
    The registry's notes hold no hub file, so there are no plans to check.
    """


# %% the registry's policy


@dataclass(frozen=True)
class RegistryPolicy:
    """
    The priority policy a registry's notes hold, beside the hub file naming the
    repositories whose plans it ranks.
    """

    registry: Repository
    """
    The repository whose notes hold the policy and the hub file.
    """

    policy: PriorityPolicy
    """
    The policy as read.
    """

    remote_root: str = GitHubAddress.WEB
    """
    Where repositories are fetched from, as :meth:`Repository.clone_url_under` takes it.
    """

    @classmethod
    def read(
        cls, registry: Repository | None, remote_root: str = GitHubAddress.WEB
    ) -> RegistryPolicy | RecommenderExitCode:
        """
        :param registry: The repository whose notes hold the policy, ``None`` for the
            registry the notes of the checkout in the working directory name.
        :param remote_root: Where repositories are fetched from.
        :raises RegistryUnreadableError: If the registry's notes branch cannot be
            fetched.
        :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
        :return: The registry's policy, or the status saying why there is none, which is
            also logged.
        """
        registry = registry or ServeSettings.registry_of_checkout(Path.cwd())
        if registry is None:
            logger.error("Name the registry: this checkout's notes name none.")
            return RecommenderExitCode.NO_REGISTRY
        text = NotesBranch.read_registry_file(
            registry, RecommenderProjectLocation.PRIORITY_POLICY, remote_root
        )
        if text is None:
            logger.error(
                f"{registry}'s notes hold no "
                f"{RecommenderProjectLocation.PRIORITY_POLICY}."
            )
            return RecommenderExitCode.NO_POLICY
        return cls(registry, PriorityPolicy.from_yaml(text), remote_root)

    def undeclared_focus_by_plan(
        self, hub: PlanHub
    ) -> dict[str, tuple[UnknownManifestValue, ...]]:
        """
        :param hub: The registry's hub file, naming the repositories whose plans to
            check.
        :raises PlansCheckoutFailedError: If a repository's plans cannot be written out.
        :return: For each valid plan of the hub's repositories that serves an area the
            policy does not declare, by ``<owner>/<repository>/<plan>``, each such
            ``focus``. A repository whose notes cannot be fetched is left out.
        """
        with tempfile.TemporaryDirectory() as scratch:
            fetched = [
                NotesBranch.fetch(
                    Repository.parse(listed),
                    hub.notes_branch,
                    self.remote_root,
                    Path(scratch) / str(position),
                )
                for position, listed in enumerate(hub.repositories)
            ]
            return {
                plan_path: found
                for notes in fetched
                if notes is not None
                for plan_path, found in self.undeclared_focus_in(notes).items()
            }

    def undeclared_focus_in(
        self, notes: NotesBranch
    ) -> dict[str, tuple[UnknownManifestValue, ...]]:
        """
        :param notes: One repository's fetched notes branch.
        :raises PlansCheckoutFailedError: If its plans cannot be written out.
        :return: As :meth:`undeclared_focus_by_plan`, for that repository's plans.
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
    :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
    """
    registry_policy = RegistryPolicy.read(registry, remote_root)
    if isinstance(registry_policy, RecommenderExitCode):
        return registry_policy
    logger.info(registry_policy.policy.render().rstrip("\n"))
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
    :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
    """
    registry_policy = RegistryPolicy.read(registry, remote_root)
    if isinstance(registry_policy, RecommenderExitCode):
        return registry_policy
    hub = PlanHub.from_registry(registry_policy.registry, remote_root)
    if hub is None:
        logger.error(
            f"{registry_policy.registry}'s notes hold no hub file, so no plan was "
            "checked."
        )
        return RecommenderExitCode.NO_HUB
    undeclared = registry_policy.undeclared_focus_by_plan(hub)
    if not undeclared:
        return RecommenderExitCode.SUCCESS
    for plan_path, found in undeclared.items():
        for focus in found:
            logger.error(f"{plan_path}: {focus.error_message()}")
    declared = ", ".join(registry_policy.policy.focus_area_names) or "none so far"
    logger.error(
        f"Name one of the policy's focus areas ({declared}), or declare the area in "
        f"focus_areas of {RecommenderProjectLocation.PRIORITY_POLICY.name}."
    )
    return RecommenderExitCode.UNDECLARED_FOCUS
