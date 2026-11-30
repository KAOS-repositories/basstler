"""
The links of a session's work, shown as each of its turns ends: each plan's page on the
plan site and tracking issue, and every pull request the session worked on.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubReader, GitHubRestClient
from basstler.github.remote import GitHubRemote
from basstler.github.repository import Repository
from basstler.github.rest_models import PullRequestPage, RestPullRequestSummary
from basstler.json_model import ValidatedJSONModel
from basstler.personal_notes.branch import PersonalNotesLocation
from basstler.plan.item_bootstrap.blockers import BranchReport
from basstler.plan.item_bootstrap.documents import PlanDocuments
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
        cls, plan: Plan, hub: PlanHub | None, notes_repository: Repository
    ) -> PlanLinks:
        """
        :param plan: The plan.
        :param hub: The hub file of the plan's notes branch, ``None`` when it has none.
        :param notes_repository: The repository whose notes hold the plan.
        :return: The plan's links.
        """
        site_url = hub.site_url if hub is not None else None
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


class SessionWork(ValidatedJSONModel):
    """
    Every pull request one session worked on, in the order it first worked on each.
    """

    pull_requests: tuple[WorkedPullRequest, ...] = ()
    """
    The pull requests.
    """

    @property
    def branches(self) -> frozenset[str]:
        """
        The branches of :attr:`pull_requests`.
        """
        return frozenset(pull_request.branch for pull_request in self.pull_requests)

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

    def with_pull_request(self, pull_request: WorkedPullRequest) -> SessionWork:
        """
        :param pull_request: A pull request the session worked on.
        :return: This work with it added last.
        """
        return SessionWork(pull_requests=(*self.pull_requests, pull_request))


# %% finding a branch's pull request


class BranchWork(ABC):
    """
    Finds the pull request a branch is open in, and the plan item tracking the branch.
    """

    @abstractmethod
    def pull_request_of(self, branch: str) -> WorkedPullRequest | None:
        """
        :param branch: A branch of the checkout's repository.
        :return: The pull request open from it, ``None`` when there is none.
        """


@dataclass(frozen=True)
class GitHubBranchWork(BranchWork):
    """
    Reads a branch's open pull request from GitHub, and its plan item and plan from the
    checkout's personal-notes branch.
    """

    git: GitCommandRunner
    """
    The checkout the session works in.
    """

    github: GitHubReader
    """
    What lists the repository's pull requests.
    """

    def pull_request_of(self, branch: str) -> WorkedPullRequest | None:
        repository = Repository.from_name_or_remote(None, self.git)
        listed = self.github.get_entries(
            repository.open_pull_requests_from_branch_path(branch)
        )
        if not listed:
            return None
        summary = RestPullRequestSummary.from_json(listed[0])
        report = BranchReport.of_branch(branch, self.git.working_directory)
        if report.plan_identifier is None or report.item is None:
            return WorkedPullRequest(
                number=summary.number,
                page_url=summary.page_url,
                title=summary.title,
                branch=branch,
            )
        plan = Plan.from_mapping(
            PlanDocuments.load(
                report.plan_identifier, self.git.working_directory
            ).manifest
        )
        notes_repository = self.notes_repository()
        hub = PlanHub.from_yaml(
            self.git.file_at(
                FetchedBranchReference.PERSONAL_NOTES, SiteProjectLocation.PLAN_HUB
            )
        )
        links = PlanLinks.of_plan(plan, hub, notes_repository)
        return WorkedPullRequest(
            number=summary.number,
            page_url=summary.page_url,
            title=summary.title,
            branch=branch,
            plan=links,
            item_page_url=(
                SiteAddress(hub.site_url).item_url(
                    notes_repository, plan.id, report.item.item_identifier
                )
                if links.page_url is not None
                else None
            ),
        )

    def notes_repository(self) -> Repository:
        """
        :return: The repository the checkout's personal notes live on.
        """
        location = PersonalNotesLocation.resolve(self.git.working_directory, os.environ)
        return Repository.from_remote_url(GitHubRemote(self.git, location.remote).url)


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
        :return: What the session worked on, with the checked-out branch's open pull
            request recorded when it is not yet.
        """
        work = self.read()
        branch = self.git.checked_out_branch()
        if not branch or branch in work.branches:
            return work
        pull_request = self.branch_work.pull_request_of(branch)
        if pull_request is None:
            return work
        work = work.with_pull_request(pull_request)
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
        return SessionLinks(
            git, turn.session_id, GitHubBranchWork(git, GitHubRestClient())
        ).describe()
