"""
The GitHub Actions workflows publishing the plan site writes, and the parsed shape of a
written one.
"""

from __future__ import annotations

import getpass
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import yaml

from basstler.class_property import classproperty
from basstler.environment import GitHubCredentialVariable
from basstler.github.actions_secret import ActionsSecret
from basstler.github.repository import Repository
from basstler.github.basstler_project import BasstlerWorkflowInput
from basstler.github.workflows import ActivityType, TriggerEvent
from basstler.json_model import JSONModel
from basstler.locations import ActionsWorkflowFile, WorkflowLocation
from basstler.plan_site.locations import SiteWorkflowLocation
from basstler.plan_site.exceptions import PlanSiteTokenNotEnteredError
from basstler.render_common import create_template_environment
from basstler.upstream_reviews.action.branch import BasstlerSource

if TYPE_CHECKING:
    from basstler.plan_site.site_repository import SiteRepository

# %% names


class PlanSiteSecret(ActionsSecret):
    """
    The Actions secrets the plan site's workflows read.
    """

    TOKEN = "PLAN_SITE_TOKEN"
    """
    The user's fine-grained token, stored on each notes repository, that lets its
    dispatch workflow start the build in the site repository.
    """

    READ_TOKEN = "PLAN_SITE_READ_TOKEN"
    """
    The user's read-only token, stored on the site repository, that lets the build
    read private repositories.
    """

    @classproperty
    def private_repository_correction(cls) -> str:
        """
        How the build comes to read a private repository, as a clause of a correction.
        """
        return (
            f"for a private repository, store a read-only token as {cls.READ_TOKEN} on "
            "the site repository and re-run plan_site.publication "
            "(/setup-personal-notes), so the site workflow passes it to the build"
        )

    def read_value(self) -> str:
        """
        :return: The secret's value, typed at a hidden terminal prompt.
        :raises PlanSiteTokenNotEnteredError: If no terminal is attached or nothing was
            typed.
        """
        if not sys.stdin.isatty():
            raise PlanSiteTokenNotEnteredError(self, terminal=False)
        value = getpass.getpass(f"{self}: ").strip()
        if not value:
            raise PlanSiteTokenNotEnteredError(self, terminal=True)
        return value


class PlanSiteJob(StrEnum):
    """
    The job each of the plan site's workflows runs.
    """

    BUILD = "build"
    """
    The site workflow's job, which calls basstler's build.
    """

    DISPATCH = "dispatch"
    """
    The dispatch workflow's job, which starts the site workflow.
    """

    BOARD = "update"
    """
    The board workflow's job, which calls basstler's board update.
    """


class GitHubCommandLineOption(StrEnum):
    """
    The ``gh`` options the plan site's workflows pass.
    """

    REPOSITORY = "--repo"
    """
    The ``owner/name`` repository a command acts on.
    """


class BuildInput(StrEnum):
    """
    The inputs of basstler's reusable build, :attr:`SiteWorkflowLocation.PLAN_SITE_BUILD`,
    beside :class:`BasstlerWorkflowInput`.
    """

    REGISTRY = "registry"
    """
    The ``owner/name`` repository whose notes hold the complete hub file.
    """


class BoardInput(StrEnum):
    """
    The inputs of basstler's reusable board update,
    :attr:`SiteWorkflowLocation.PLAN_BOARD_UPDATE`, beside :class:`BasstlerWorkflowInput`.
    """

    NOTES_BRANCH = "notes_branch"
    """
    The calling repository's notes branch, which holds its plans.
    """


class BuildSecret(StrEnum):
    """
    The secrets basstler's reusable build, :attr:`SiteWorkflowLocation.PLAN_SITE_BUILD`,
    accepts.
    """

    READ_TOKEN = "read_token"
    """
    The token that reads the notes repositories in place of the site repository's own.
    """


class PlanSiteTemplate(StrEnum):
    """
    The templates in :attr:`ShippedPath.TEMPLATES` the site's workflows and the
    token's store command are rendered from.
    """

    SITE_WORKFLOW = "plan_site_workflow.yml"
    """
    The workflow on the site repository.
    """

    DISPATCH_WORKFLOW = "plan_site_dispatch_workflow.yml"
    """
    The workflow on a notes branch.
    """

    MERGE_WORKFLOW = "plan_site_merge_workflow.yml"
    """
    The workflow on a notes repository's default branch.
    """

    BOARD_WORKFLOW = "plan_board_workflow.yml"
    """
    The workflow on a private repository's notes and default branches.
    """

    STORE_TOKEN_COMMAND = "plan_site_store_token_command.sh"
    """
    The command a user runs on their own computer to prove the token by starting the
    site's build with it, then store it in every repository the site publishes.
    """

    def render(self, **context: Any) -> str:
        """
        :param context: The values the template substitutes, by name.
        :return: The rendered file, without its final newline.
        """
        template = create_template_environment().get_template(self.value)
        return template.render(**context).rstrip("\n")


# %% a written workflow, parsed


class WorkflowKey(StrEnum):
    """
    Every key read out of a workflow file.
    """

    TRIGGERS = "on"
    """
    The events that start the workflow, by event.
    """

    BRANCHES = "branches"
    """
    The branches a push to starts the workflow, under :attr:`TriggerEvent.PUSH`.
    """

    JOBS = "jobs"
    """
    The workflow's jobs, by job.
    """

    CONDITION = "if"
    """
    The expression a job runs only when true.
    """

    CALLED_WORKFLOW = "uses"
    """
    The reusable workflow a job calls, as ``owner/name/path@branch-or-tag``.
    """

    INPUTS = "with"
    """
    The inputs a job passes to its called workflow, by input.
    """

    SECRETS = "secrets"
    """
    The secrets a job passes to its called workflow, by secret.
    """

    STEPS = "steps"
    """
    A job's steps, in order.
    """

    ENVIRONMENT = "env"
    """
    The environment variables a step sets, by variable.
    """

    COMMAND = "run"
    """
    The shell command a step runs.
    """


@dataclass(frozen=True)
class WorkflowStep(JSONModel):
    """
    One step of a job that runs a shell command.
    """

    command: str
    """
    The shell command.
    """

    environment: dict[str, str] = field(default_factory=dict)
    """
    The environment variables it sets, by variable.
    """

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> WorkflowStep:
        """
        :param data: One step.
        :return: The parsed step.
        """
        return cls(data[WorkflowKey.COMMAND], data.get(WorkflowKey.ENVIRONMENT, {}))


@dataclass(frozen=True)
class WorkflowJob(JSONModel):
    """
    One job of a workflow: either it calls a reusable workflow or it runs steps.
    """

    condition: str | None = None
    """
    The expression it runs only when true, ``None`` when it always runs.
    """

    called_workflow: str | None = None
    """
    The reusable workflow it calls, as ``owner/name/path@branch-or-tag``.
    """

    inputs: dict[str, str] = field(default_factory=dict)
    """
    The inputs it passes to :attr:`called_workflow`, by input.
    """

    steps: list[WorkflowStep] = field(default_factory=list)
    """
    The steps it runs, in order.
    """

    secrets: dict[str, str] = field(default_factory=dict)
    """
    The secrets it passes to :attr:`called_workflow`, by secret.
    """

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> WorkflowJob:
        """
        :param data: One job.
        :return: The parsed job.
        """
        return cls(
            data.get(WorkflowKey.CONDITION),
            data.get(WorkflowKey.CALLED_WORKFLOW),
            data.get(WorkflowKey.INPUTS, {}),
            [WorkflowStep.from_json(step) for step in data.get(WorkflowKey.STEPS, [])],
            data.get(WorkflowKey.SECRETS, {}),
        )


@dataclass(frozen=True)
class WorkflowFile(JSONModel):
    """
    What a written workflow file says about when it runs and what its jobs do.
    """

    pushed_branches: list[str]
    """
    The branches a push to starts it, empty when no push does.
    """

    jobs: dict[str, WorkflowJob]
    """
    Its jobs, by job.
    """

    @classmethod
    def from_yaml(cls, workflow_text: str) -> WorkflowFile:
        """
        :param workflow_text: The workflow file's text.
        :return: The parsed workflow, every value read as text.
        """
        return cls.from_json(yaml.load(workflow_text, Loader=yaml.BaseLoader))

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> WorkflowFile:
        """
        :param data: The whole workflow file.
        :return: The parsed workflow.
        """
        push = data[WorkflowKey.TRIGGERS].get(TriggerEvent.PUSH, {})
        return cls(
            push.get(WorkflowKey.BRANCHES, []),
            {
                job: WorkflowJob.from_json(job_data)
                for job, job_data in data[WorkflowKey.JOBS].items()
            },
        )


# %% the workflows publishing writes


@dataclass(frozen=True)
class PlanSiteWorkflow(ABC):
    """
    A workflow file publishing writes, rendered from its template.
    """

    @classproperty
    @abstractmethod
    def location(cls) -> ActionsWorkflowFile:
        """
        Where the workflow is written, relative to its branch's root.
        """

    @classproperty
    @abstractmethod
    def template(cls) -> PlanSiteTemplate:
        """
        The template it is rendered from.
        """

    @property
    @abstractmethod
    def template_values(self) -> dict[str, Any]:
        """
        :return: The values :attr:`template` substitutes, by name.
        """

    @property
    def text(self) -> str:
        """:return: The workflow."""
        return self.template.render(**self.template_values)


@dataclass(frozen=True)
class SiteWorkflow(PlanSiteWorkflow):
    """
    The site repository's workflow, which calls basstler's build.
    """

    branch_or_tag: str
    """
    The basstler branch or release tag whose build it runs.
    """

    registry: Repository
    """
    The repository whose notes hold the complete hub file.
    """

    @classproperty
    def location(cls) -> ActionsWorkflowFile:
        return WorkflowLocation.PLAN_SITE

    @classproperty
    def template(cls) -> PlanSiteTemplate:
        return PlanSiteTemplate.SITE_WORKFLOW

    @classmethod
    def from_yaml(cls, workflow_text: str) -> SiteWorkflow:
        """
        :param workflow_text: A site workflow as written on the site repository.
        :return: The workflow it is.
        """
        inputs = WorkflowFile.from_yaml(workflow_text).jobs[PlanSiteJob.BUILD].inputs
        return cls(
            inputs[BasstlerWorkflowInput.BRANCH_OR_TAG],
            Repository.parse(inputs[BuildInput.REGISTRY]),
        )

    @property
    def template_values(self) -> dict[str, Any]:
        return {
            "job": PlanSiteJob.BUILD,
            "called_workflow": (
                f"{BasstlerSource.REPOSITORY}/"
                f"{SiteWorkflowLocation.PLAN_SITE_BUILD.as_posix()}@{self.branch_or_tag}"
            ),
            "inputs": {
                BasstlerWorkflowInput.BRANCH_OR_TAG: self.branch_or_tag,
                BuildInput.REGISTRY: self.registry.full_name,
            },
            "secrets": {
                BuildSecret.READ_TOKEN: f"${{{{ secrets.{PlanSiteSecret.READ_TOKEN} }}}}"
            },
        }


@dataclass(frozen=True)
class DispatchWorkflow(PlanSiteWorkflow):
    """
    The notes branch's workflow that starts the site workflow on every push to it.
    """

    notes_repository: Repository
    """
    The repository the notes branch belongs to.
    """

    notes_branch: str
    """
    The notes branch.
    """

    site: SiteRepository
    """
    The site repository, whose default branch the site workflow is started on.
    """

    @classproperty
    def location(cls) -> ActionsWorkflowFile:
        return SiteWorkflowLocation.PLAN_SITE_DISPATCH

    @classproperty
    def template(cls) -> PlanSiteTemplate:
        return PlanSiteTemplate.DISPATCH_WORKFLOW

    @property
    def template_values(self) -> dict[str, Any]:
        return {
            "job": PlanSiteJob.DISPATCH,
            "repository_option": GitHubCommandLineOption.REPOSITORY,
            "notes_repository": self.notes_repository.full_name,
            "notes_branch": self.notes_branch,
            "site_repository": self.site.repository.full_name,
            "site_workflow_name": SiteWorkflow.location.name,
            "token_variable": GitHubCredentialVariable.GH_TOKEN,
            "token_secret": PlanSiteSecret.TOKEN,
            "token_form_url": self.site.token_form_url(),
            "secrets_page": self.notes_repository.new_actions_secret_url,
        }


@dataclass(frozen=True)
class MergeWorkflow(PlanSiteWorkflow):
    """
    The notes repository's default-branch workflow that starts the site workflow
    whenever one of its pull requests changes state.
    """

    dispatch: DispatchWorkflow
    """
    The notes branch's workflow, whose build start this one runs on a merge instead of a
    push.
    """

    @classproperty
    def location(cls) -> ActionsWorkflowFile:
        return SiteWorkflowLocation.PLAN_SITE_MERGE

    @classproperty
    def template(cls) -> PlanSiteTemplate:
        return PlanSiteTemplate.MERGE_WORKFLOW

    @classproperty
    def pull_request_activities(cls) -> tuple[ActivityType, ...]:
        """
        The pull request changes that start the build: every change of its draft, open,
        merged or closed state.
        """
        return (
            ActivityType.OPENED,
            ActivityType.REOPENED,
            ActivityType.READY_FOR_REVIEW,
            ActivityType.CONVERTED_TO_DRAFT,
            ActivityType.CLOSED,
        )

    @property
    def template_values(self) -> dict[str, Any]:
        return {
            **self.dispatch.template_values,
            "pull_request_activities": [
                activity.value for activity in self.pull_request_activities
            ],
        }


@dataclass(frozen=True)
class BoardWorkflow(PlanSiteWorkflow):
    """
    A private repository's workflow that rewrites each plan's board on its tracking
    issue whenever a plan or one of its pull requests changes.
    """

    branch_or_tag: str
    """
    The basstler branch or release tag whose board update it runs.
    """

    notes_branch: str
    """
    The repository's notes branch, which holds its plans.
    """

    @classproperty
    def location(cls) -> ActionsWorkflowFile:
        return SiteWorkflowLocation.PLAN_BOARD

    @classproperty
    def template(cls) -> PlanSiteTemplate:
        return PlanSiteTemplate.BOARD_WORKFLOW

    @property
    def template_values(self) -> dict[str, Any]:
        return {
            "job": PlanSiteJob.BOARD,
            "notes_branch": self.notes_branch,
            "pull_request_activities": [
                activity.value for activity in MergeWorkflow.pull_request_activities
            ],
            "called_workflow": (
                f"{BasstlerSource.REPOSITORY}/"
                f"{SiteWorkflowLocation.PLAN_BOARD_UPDATE.as_posix()}@{self.branch_or_tag}"
            ),
            "inputs": {
                BasstlerWorkflowInput.BRANCH_OR_TAG: self.branch_or_tag,
                BoardInput.NOTES_BRANCH: self.notes_branch,
            },
        }
