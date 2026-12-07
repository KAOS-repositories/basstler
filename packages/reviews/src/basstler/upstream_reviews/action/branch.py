"""
Installing the upstream-reviews Action on the fork's own branch.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any

from basstler.git.remote import Remote
from basstler.class_property import classproperty
from basstler.git.branch import Branch
from basstler.git.commands import CommitTrailer, GitCommandRunner
from basstler.git.remote_branch import RemoteBranch
from basstler.regular_expression import (
    Anchor,
    CharacterClass,
    RegularExpression,
    Separator,
)
from basstler.render_common import create_template_environment
from basstler.upstream_reviews.environment import UpstreamReviewsVariable
from basstler.github.basstler_project import BasstlerProject, BasstlerWorkflowInput
from basstler.github.repository import PullRequestReference

# %% the Action branch's names


class ActionBranch(StrEnum):
    """
    Where the Action lives in the fork.
    """

    NAME = "basstler/upstream-reviews"
    """
    The branch, outside both the fork's default branch and the ``claude/`` branches
    stack maintenance owns.
    """

    REQUESTS = "basstler/upstream-reviews-requests"
    """
    Where each request gets a branch of its own, holding the request and then its
    result, so no two reads ever write the same branch.
    """

    REFRESHES = "basstler/upstream-reviews-refresh"
    """
    Where each fork pull request gets a branch of its own, whose every push asks the
    mirror to read the pull request's upstream review again.
    """

    @classmethod
    def for_refresh(cls, fork_pull_request: PullRequestReference) -> str:
        """
        :param fork_pull_request: A fork pull request.
        :return: The branch whose pushes refresh that pull request's mirror.
        """
        return f"{cls.REFRESHES}/{fork_pull_request.number}"

    @classmethod
    def for_request(cls, identifier: str) -> str:
        """
        :param identifier: A request's identifier.
        :return: The branch carrying that request and its result.
        """
        return f"{cls.REQUESTS}/{identifier}"

    @staticmethod
    def request_commit_message(subject: str, identifier: str) -> str:
        """
        :param subject: What the commit does.
        :param identifier: The request whose branch the commit is on.
        :return: The message, whose trailer marks the branch as basstler's own.
        """
        return f"{subject}\n\n{CommitTrailer.ACTION_REQUEST}: {identifier}"

    @classproperty
    def install_command(cls) -> str:
        """
        How a reader is told to install the branch or bring it up to date.
        """
        return (
            '"${BASSTLER_PYTHON}" -m basstler.setup.steps install-upstream-reviews-action '
            "--branch-or-tag <the basstler release the session runs> "
            "(/setup-personal-notes runs it)"
        )


class ActionFile(StrEnum):
    """
    Every file on the Action branch and on a request's branch.
    """

    WORKFLOW = ".github/workflows/upstream-reviews.yml"
    MIRROR_WORKFLOW = ".github/workflows/upstream-reviews-mirror.yml"
    README = "README.md"
    REQUEST = "request.json"
    RESULT = "result.json"
    REFRESH = "refresh.json"

    @property
    def file_name(self) -> str:
        """:return: The file's own name, without its directory."""
        return Path(self.value).name


class BasstlerSource(StrEnum):
    """
    Where the reusable workflow and the package a run installs come from.
    """

    REPOSITORY = BasstlerProject.repository.full_name
    REUSABLE_WORKFLOW = ".github/workflows/upstream-reviews-action.yml"
    MIRROR_REUSABLE_WORKFLOW = ".github/workflows/upstream-reviews-mirror.yml"
    LATEST_RELEASE = "release"
    """
    The branch the release workflow moves to each release's tag, so it always holds the
    latest one.
    """


# %% installing


class ActionTemplate(StrEnum):
    """
    The templates in :attr:`ShippedPath.TEMPLATES` the Action's files are rendered
    from.
    """

    WORKFLOW = "upstream_reviews_action_workflow.yml"
    """
    The caller workflow.
    """

    MIRROR_WORKFLOW = "upstream_reviews_mirror_workflow.yml"
    """
    The caller workflow of the mirror.
    """

    README = "upstream_reviews_action_readme.md"
    """
    What a reader browsing the fork's branches finds there.
    """

    def render(self, **context: Any) -> str:
        """
        :param context: The values the template substitutes, by name.
        :return: The rendered file, without its final newline.
        """
        return create_template_environment().get_template(self.value).render(**context)


class InstallationState(StrEnum):
    """
    How the fork's Action compares with the release installing it.
    """

    MISSING = "missing"
    STALE = "stale"
    CURRENT = "current"


@dataclass(frozen=True)
class ActionInstallation:
    """
    The Action as one basstler release writes it.
    """

    branch_or_tag: str
    """
    The basstler branch or release tag the workflow runs.
    """

    @classproperty
    def branch_or_tag_line(cls) -> re.Pattern[str]:
        r"""
        The line of an installed workflow naming the basstler branch or tag it runs.

        >>> pattern = ActionInstallation.branch_or_tag_line
        >>> line = pattern.search("      basstler_branch_or_tag: v4.2.2\n")
        >>> line[BasstlerWorkflowInput.BRANCH_OR_TAG]
        'v4.2.2'
        """
        return RegularExpression.sequence(
            Anchor.LINE_START,
            Separator.WHITESPACE.zero_or_more(),
            f"{BasstlerWorkflowInput.BRANCH_OR_TAG}:",
            Separator.WHITESPACE.zero_or_more(),
            CharacterClass.NON_WHITESPACE.one_or_more().captured_as(
                BasstlerWorkflowInput.BRANCH_OR_TAG
            ),
            Separator.WHITESPACE.zero_or_more(),
            Anchor.LINE_END,
        ).compiled()

    @property
    def workflow(self) -> str:
        """:return: The caller workflow."""
        return ActionTemplate.WORKFLOW.render(
            requests=ActionBranch.REQUESTS,
            repository=BasstlerSource.REPOSITORY,
            reusable_workflow=BasstlerSource.REUSABLE_WORKFLOW,
            branch_or_tag=self.branch_or_tag,
        )

    @property
    def mirror_workflow(self) -> str:
        """:return: The mirror's caller workflow."""
        return ActionTemplate.MIRROR_WORKFLOW.render(
            refreshes=ActionBranch.REFRESHES,
            repository=BasstlerSource.REPOSITORY,
            mirror_reusable_workflow=BasstlerSource.MIRROR_REUSABLE_WORKFLOW,
            branch_or_tag=self.branch_or_tag,
            token_secret=UpstreamReviewsVariable.UPSTREAM_READ_TOKEN,
        )

    @property
    def files(self) -> dict[ActionFile, str]:
        """:return: What installing writes."""
        return {
            ActionFile.WORKFLOW: self.workflow,
            ActionFile.MIRROR_WORKFLOW: self.mirror_workflow,
            ActionFile.README: ActionTemplate.README.render(
                refreshes=ActionBranch.REFRESHES,
                refresh=ActionFile.REFRESH,
                mirror_workflow=ActionFile.MIRROR_WORKFLOW,
                requests=ActionBranch.REQUESTS,
                request=ActionFile.REQUEST,
                workflow=ActionFile.WORKFLOW,
                result=ActionFile.RESULT,
            ),
        }

    def state(self, branch: RemoteBranch) -> tuple[InstallationState, str | None]:
        """
        :param branch: The fork's branch.
        :return: How it compares, and the branch or tag it runs when it is installed at
            all.
        """
        tip = branch.fetch()
        workflow = (
            branch.repository.git.file_at(tip, ActionFile.WORKFLOW) if tip else None
        )
        if workflow is None:
            return InstallationState.MISSING, None
        match = self.branch_or_tag_line.search(workflow)
        installed = match[BasstlerWorkflowInput.BRANCH_OR_TAG] if match else None
        written = {
            path: branch.repository.git.file_at(tip, path) for path in self.files
        }
        if written == self.files:
            return InstallationState.CURRENT, installed
        return InstallationState.STALE, installed

    def install(self, branch: RemoteBranch) -> bool:
        """
        :param branch: The fork's branch.
        :return: Whether anything had to be pushed.
        """
        if self.state(branch)[0] is InstallationState.CURRENT:
            return False
        branch.write(
            self.files, f"Run basstler {self.branch_or_tag}'s upstream-reviews Action"
        )
        return True


# %% pruning


@dataclass(frozen=True)
class AbandonedRequests:
    """
    The request branches on the fork that no read waits for any more.
    """

    git: GitCommandRunner
    """
    The clone to work in.
    """

    remote: str
    """
    The fork's remote.
    """

    abandoned_after: timedelta = timedelta(hours=1)
    """
    How long after its last commit a request branch is abandoned; longer than any read
    waits for its result.
    """

    def identifiers(self) -> list[str]:
        """
        :return: The request of every branch basstler made whose last commit is older
            than :attr:`abandoned_after`; a branch whose last commit's request trailer
            does not name its own request is a person's, and never listed.
        """
        local = f"{RemoteBranch.local_reference_prefix}/{ActionBranch.REQUESTS}"
        self.git.fetch(
            self.remote,
            "--no-tags",
            "--no-write-fetch-head",
            "--prune",
            f"+{Branch.namespace}/{ActionBranch.REQUESTS}/*:{local}/*",
        )
        listed = self.git.run(
            "for-each-ref", "--format=%(committerdate:unix) %(refname)", local
        )
        oldest_waited_for = time.time() - self.abandoned_after.total_seconds()
        old = [
            reference.removeprefix(f"{local}/")
            for committed, reference in (line.split() for line in listed.splitlines())
            if int(committed) < oldest_waited_for
        ]
        return [
            identifier
            for identifier in old
            if self.git.trailer_value(
                f"{local}/{identifier}", CommitTrailer.ACTION_REQUEST
            )
            == identifier
        ]

    def delete(self) -> list[str]:
        """
        Delete every abandoned request branch from the fork.

        :return: The identifiers of the deleted requests.
        :raises GitCommandFailed: If the fork refuses a deletion.
        """
        identifiers = self.identifiers()
        for identifier in identifiers:
            RemoteBranch(
                Remote(self.git, self.remote), ActionBranch.for_request(identifier)
            ).delete().raise_if_failed()
        return identifiers
