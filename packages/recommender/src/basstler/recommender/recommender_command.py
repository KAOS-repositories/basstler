"""
The ``basstler recommender`` commands: checking the owner's priority policy.
"""

from __future__ import annotations

from pathlib import Path

from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.github.repository import GitHubAddress
from basstler.github.repository_option import RepositoryOption
from basstler.plan.validation_configuration import ValidationConfiguration
from basstler.plan_site.local_commands import ServeSettings
from basstler.recommender.locations import RecommenderProjectLocation
from basstler.recommender.priority_policy import PriorityPolicy
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""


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
    Print the priority policy the registry's notes hold, once it reads as valid for the
    checkout's playbook.

    :param registry: The repository whose notes hold the policy, by default the
        registry the checkout's notes name.
    :param remote_root: Where repositories are fetched from: GitHub, or a directory
        standing in for it.
    :raises pydantic.ValidationError: If the policy file breaks a rule of the policy.
    :raises UndeclaredFocusArea: If a weekly target or a topic names an area the checkout's
        playbook does not declare.
    """
    registry = registry or ServeSettings.registry_of_checkout(Path.cwd())
    if registry is None:
        logger.error("Name the registry: this checkout's notes name none.")
        return RecommenderExitCode.NO_REGISTRY
    policy = PriorityPolicy.from_registry(
        registry, ValidationConfiguration.from_project(Path.cwd()), remote_root
    )
    if policy is None:
        logger.error(
            f"{registry}'s notes hold no {RecommenderProjectLocation.PRIORITY_POLICY}."
        )
        return RecommenderExitCode.NO_POLICY
    logger.info(policy.render().rstrip("\n"))
    return RecommenderExitCode.SUCCESS
