"""
The links of a session's work, shown as each of its turns ends: each plan's page on the
plan site and tracking issue, and every pull request the session worked on.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from pathlib import Path, PurePath

import yaml

from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubAttemptReader
from basstler.github.remote import GitHubRemote
from basstler.github.repository import Repository
from basstler.github.repository_visibility import ReaderWithoutCredential
from basstler.github.rest_models import PullRequestPage, RestPullRequestSummary
from basstler.json_model import ValidatedJSONModel
from basstler.personal_notes.branch import PersonalNotesLocation
from basstler.locations import ProjectLocation
from basstler.plan.manifest_tools import BranchIndex
from basstler.plan.model import PlanDocument
from basstler.plan.structure import Plan
from basstler.plan_site.hub import PlanHub, SiteAddress
from basstler.plan_site.locations import (
    SessionLinksLocation,
    SiteProjectLocation,
    SiteTemplate,
)
from basstler.playbook.turn_end import EndingTurn, TurnEndNotice
from basstler.render_common import TemplatePage
from basstler.shell_configuration import FetchedBranchReference
from basstler.text_file import TextFile

# %% what a session worked on


class PlanLinks(ValidatedJSONModel):
    """
    Where one plan is shown: its page on the plan site and its tracking issue.
    """

    plan_identifier: str
    """
    The plan's id.
    """

    page_url: str | None = None
    """
    The plan's page on the plan site, ``None`` when its repository has no site.
    """

    tracking_issue_url: str | None = None
    """
    The plan's tracking issue, ``None`` when it names none.
    """

    @classmethod
    def of_plan(
        cls, plan: Plan, hub: PlanHub | None, notes_repository: Repository | None
    ) -> PlanLinks:
        """
        :param plan: The plan.
        :param hub: The hub file of the plan's notes branch, ``None`` when it has none.
        :param notes_repository: The repository whose notes hold the plan, ``None``
            when they are not on GitHub, where no plan site publishes them.
        :return: The plan's links.
        """
        site_url = hub.site_url if hub is not None and notes_repository else None
        return cls(
            plan_identifier=plan.id,
            page_url=(
                SiteAddress(site_url).plan_url(notes_repository, plan.id)
                if site_url
                else None
            ),
            tracking_issue_url=(
                Repository.parse(plan.default_repository).issue_url(plan.tracking_issue)
                if plan.tracking_issue is not None
                else None
            ),
        )


class WorkedPullRequest(PullRequestPage):
    """
    A pull request a session worked on, with the plan item its branch is tracked as.
    """

    title: str
    """
    The pull request's title.
    """

    branch: str
    """
    The branch it was opened from.
    """

    plan: PlanLinks | None = None
    """
    The links of the plan tracking the branch, ``None`` when no plan does.
    """

    item_page_url: str | None = None
    """
    The item's card on the plan site, ``None`` when the plan or the site is missing.
    """


@dataclass(frozen=True)
class BranchWithoutPullRequest:
    """
    GitHub's answer that no pull request is open from a branch.
    """

    branch: str
    """
    The branch.
    """


class SessionWork(ValidatedJSONModel):
    """
    Every pull request one session worked on, in the order it first worked on each.
    """

    pull_requests: tuple[WorkedPullRequest, ...] = ()
    """
    The pull requests.
    """

    branches_without_pull_request: tuple[str, ...] = ()
    """
    The branches GitHub answered no pull request is open from, looked up once a session.
    """

    @property
    def looked_up_branches(self) -> frozenset[str]:
        """
        Every branch whose pull request was looked up and answered.
        """
        return frozenset(
            (
                *(pull_request.branch for pull_request in self.pull_requests),
                *self.branches_without_pull_request,
            )
        )

    @property
    def plans(self) -> list[PlanLinks]:
        """
        The links of every plan tracking one of :attr:`pull_requests`, each once.
        """
        plans = {
            pull_request.plan.plan_identifier: pull_request.plan
            for pull_request in self.pull_requests
            if pull_request.plan is not None
        }
        return list(plans.values())

    def with_answer(
        self, answer: WorkedPullRequest | BranchWithoutPullRequest
    ) -> SessionWork:
        """
        :param answer: What a branch's lookup answered.
        :return: This work with it recorded last.
        """
        if isinstance(answer, BranchWithoutPullRequest):
            return replace(
                self,
                branches_without_pull_request=(
                    *self.branches_without_pull_request,
                    answer.branch,
                ),
            )
        return replace(self, pull_requests=(*self.pull_requests, answer))


# %% finding a branch's pull request


class BranchWork(ABC):
    """
    Finds the pull request a branch is open in, and the plan item tracking the branch.
    """

    @abstractmethod
    def pull_request_of(
        self, branch: str
    ) -> WorkedPullRequest | BranchWithoutPullRequest | None:
        """
        :param branch: A branch of the checkout's repository.
        :return: The pull request open from it, that none is, or ``None`` when it could
            not be looked up: no GitHub repository, no credential, or no answer.
        """


@dataclass(frozen=True)
class GitHubBranchWork(BranchWork):
    """
    Reads a branch's open pull request from GitHub, and its plan item and plan from the
    personal-notes branch as the session last fetched it.
    """

    git: GitCommandRunner
    """
    The checkout the session works in.
    """

    github: GitHubAttemptReader
    """
    What lists the repository's pull requests, answering as unreachable without a
    credential.
    """

    def pull_request_of(
        self, branch: str
    ) -> WorkedPullRequest | BranchWithoutPullRequest | None:
        repository = GitHubRemote(self.git, "origin").github_repository
        if repository is None:
            return None
        answer = self.github.attempt_get(
            repository.open_pull_requests_from_branch_path(branch)
        )
        if answer.failure is not None:
            return None
        if not answer.body:
            return BranchWithoutPullRequest(branch)
        summary = RestPullRequestSummary.from_json(answer.body[0])
        pull_request = WorkedPullRequest(
            number=summary.number,
            page_url=summary.page_url,
            title=summary.title,
            branch=branch,
        )
        plan = self.plan_tracking(branch)
        if plan is None:
            return pull_request
        notes_repository = self.notes_repository()
        hub = PlanHub.from_yaml(self.read_notes(SiteProjectLocation.PLAN_HUB))
        links = PlanLinks.of_plan(plan, hub, notes_repository)
        item = next((item for item in plan.items if item.branch == branch), None)
        if links.page_url is None or notes_repository is None or item is None:
            return replace(pull_request, plan=links)
        return replace(
            pull_request,
            plan=links,
            item_page_url=SiteAddress(hub.site_url).item_url(
                notes_repository, plan.id, item.identifier
            ),
        )

    def read_notes(self, path: str | PurePath) -> str | None:
        """
        :param path: A file's path on the personal-notes branch.
        :return: Its text as the session last fetched the branch, ``None`` when it was
            never fetched or holds no such file.
        """
        return self.git.file_at(FetchedBranchReference.PERSONAL_NOTES, path)

    def plan_tracking(self, branch: str) -> Plan | None:
        """
        :param branch: A branch of the checkout's repository.
        :return: The plan the notes' branch index names for it, ``None`` when none does.
        """
        index = self.read_notes(ProjectLocation.PLAN_BRANCH_INDEX)
        plan_identifier = BranchIndex.plan_for_branch(index or "", branch)
        if plan_identifier is None:
            return None
        manifest = self.read_notes(
            PlanDocument.MANIFEST.path_within_notes_branch(plan_identifier)
        )
        if manifest is None:
            return None
        return Plan.from_mapping(yaml.safe_load(manifest))

    def notes_repository(self) -> Repository | None:
        """
        :return: The GitHub repository the checkout's personal notes live on, ``None``
            when they live elsewhere.
        """
        location = PersonalNotesLocation.resolve(self.git.working_directory, os.environ)
        return GitHubRemote(self.git, location.remote).github_repository


# %% the session's record


@dataclass(frozen=True)
class SessionLinks(TemplatePage):
    """
    Records the pull request of the checked-out branch as one the session worked on, and
    renders the links of everything it worked on.
    """

    git: GitCommandRunner
    """
    The checkout the session works in.
    """

    session_id: str
    """
    The session whose work is recorded.
    """

    branch_work: BranchWork
    """
    What finds a branch's pull request and plan item.
    """

    @classproperty
    def template(cls) -> str:
        return SiteTemplate.SESSION_LINKS.name

    @property
    def record(self) -> Path:
        """
        The file the session's work is recorded in, one per session.
        """
        directory = self.git.repository_state_path(SessionLinksLocation.DIRECTORY)
        return directory / f"{self.session_id}.json"

    def read(self) -> SessionWork:
        """
        :return: What the session worked on so far, nothing when nothing is recorded.
        """
        if not self.record.exists():
            return SessionWork()
        return SessionWork.from_json(json.loads(TextFile(self.record).read()))

    def write(self, work: SessionWork) -> None:
        """
        :param work: What the session worked on.
        """
        self.record.parent.mkdir(parents=True, exist_ok=True)
        TextFile(self.record).write(json.dumps(work.to_json(), indent=2))

    def recorded_work(self) -> SessionWork:
        """
        :return: What the session worked on, with the checked-out branch's lookup
            recorded when it is not yet and GitHub answered it.
        """
        work = self.read()
        branch = self.git.checked_out_branch()
        if not branch or branch in work.looked_up_branches:
            return work
        answer = self.branch_work.pull_request_of(branch)
        if answer is None:
            return work
        work = work.with_answer(answer)
        self.write(work)
        return work

    def describe(self) -> str | None:
        """
        :return: The links of the session's plans and pull requests, ``None`` while it
            worked on none.
        """
        work = self.recorded_work()
        if not work.pull_requests:
            return None
        return self.render_template(work=work).strip()


# %% the notice


@dataclass(frozen=True)
class SessionLinksNotice(TurnEndNotice):
    """
    Shows, as each turn ends, the links of the session's plans and pull requests.
    """

    def describe(self, project_root: Path, turn: EndingTurn) -> str | None:
        git = GitCommandRunner(project_root)
        github = ReaderWithoutCredential.client_from_environment_or_this()
        return SessionLinks(
            git, turn.session_id, GitHubBranchWork(git, github)
        ).describe()
