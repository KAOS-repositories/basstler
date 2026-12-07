"""
The live state of one plan item that its brief reports: each section either checked,
with what it found, or not checked, with why.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from functools import cached_property
from inspect import isabstract
from pathlib import Path
from typing import Any

from basstler.class_property import classproperty
from basstler.git.commands import GitCommandRunner
from basstler.github.client import GitHubReader
from basstler.github.exceptions import GitHubRequestFailed
from basstler.github.issue import PostedIssueComment
from basstler.github.pull_request_models import (
    CheckResult,
    UpstreamPullRequestSnapshot,
)
from basstler.github.pull_request_source import (
    GitHubPullRequestSource,
    PullRequestSource,
)
from basstler.github.pull_request_state import (
    LivePullRequests,
    LiveState,
    PullRequestRecord,
)
from basstler.github.repository import PullRequestReference, Repository
from basstler.github.review_models import ReviewThread
from basstler.json_model import JSONSerializable
from basstler.locations import ClaudeCodeVariable
from basstler.plan.model import ManifestKey, PlanItem, PlanManifest
from basstler.regular_expression import (
    CharacterClass,
    CharacterSet,
    RegularExpression,
)
from basstler.stack.merge_probe import MergeProbe
from basstler.upstream_reviews.readers import RestPullRequestReader

# %% the verdict


class BriefVerdict(StrEnum):
    """
    What the live state of an item comes to, from best to worst.
    """

    CLEAN = "clean"
    """
    Every section was checked and found nothing to act on.
    """

    NOT_FULLY_CHECKED = "not fully checked"
    """
    Nothing to act on was found, but at least one section was not checked.
    """

    NEEDS_ATTENTION = "needs attention"
    """
    At least one section found something to act on.
    """

    @classmethod
    def worst_of(cls, verdicts: Iterable[BriefVerdict]) -> BriefVerdict:
        """
        :param verdicts: The verdicts of every section.
        :return: The worst of them; :attr:`CLEAN` when there are none.
        """
        order = list(cls)
        return max(verdicts, key=order.index, default=cls.CLEAN)


# %% what one section found


class SectionReading(JSONSerializable, ABC):
    """
    What reading one section of an item's live state gave.
    """

    @property
    @abstractmethod
    def verdict(self) -> BriefVerdict:
        """
        What this section comes to.
        """


@dataclass(frozen=True)
class CheckedSection(SectionReading):
    """
    A section that was read, with what it found.
    """

    findings: list[str]
    """
    One text per thing found, most relevant first.
    """

    findings_need_attention: bool
    """
    Whether a finding is something to act on, rather than something to know.
    """

    maximum_shown_findings: int = 3
    """
    The most findings the section shows; the rest are counted.
    """

    maximum_finding_length: int = 80
    """
    The most characters one shown finding keeps of its first line.
    """

    @property
    def verdict(self) -> BriefVerdict:
        if self.findings and self.findings_need_attention:
            return BriefVerdict.NEEDS_ATTENTION
        return BriefVerdict.CLEAN

    def to_json(self) -> dict[str, Any]:
        """
        :return: The first :attr:`maximum_shown_findings` findings, each cut to one
            line, then how many more there are, under ``found``.
        """
        shown = [
            self.shortened(finding)
            for finding in self.findings[: self.maximum_shown_findings]
        ]
        hidden = len(self.findings) - len(shown)
        if hidden:
            shown.append(self.hidden_count(hidden))
        return {"found": shown}

    @staticmethod
    def hidden_count(hidden: int) -> str:
        """
        :param hidden: How many findings are not shown.
        :return: The line saying so.
        """
        return f"… and {hidden} more"

    def shortened(self, finding: str) -> str:
        """
        :param finding: A finding, possibly over several lines.
        :return: Its first line, cut to :attr:`maximum_finding_length` characters.
        """
        first_line = finding.strip().split("\n", 1)[0].strip()
        if len(first_line) <= self.maximum_finding_length:
            return first_line
        return first_line[: self.maximum_finding_length - 1] + "…"


class UncheckedReason(StrEnum):
    """
    Why a section was not checked, where the reason is the same for every item.
    """

    OUTSIDE_CLOUD_SESSION = (
        "review state is read only through a Claude Code cloud session's proxy"
    )
    """
    Checks and threads are read together, and only that proxy serves threads' resolved
    state over REST.
    """

    NO_TRACKING_ISSUE = "the plan has no tracking issue"
    """
    There are no tracking-issue comments to read.
    """

    BRANCHES_UNKNOWN = "the pull request's base or the item's branch is not known"
    """
    A merge needs both branches by name.
    """

    REPOSITORY_NOT_CHECKED_OUT = "the pull request's repository is not this checkout's"
    """
    Its branches are fetched only from the checkout's own remote.
    """

    UPSTREAM_NOT_MIRRORED = (
        "the fork's pull request carries no mirror of its upstream's state yet"
    )
    """
    The upstream is never read directly, and nothing mirrors it onto the fork yet.
    """


@dataclass(frozen=True)
class UncheckedSection(SectionReading):
    """
    A section that was not read, with why.
    """

    reason: str
    """
    Why it was not read, as a phrase.
    """

    @classmethod
    def unreadable(
        cls, repository: Repository, failure: GitHubRequestFailed
    ) -> UncheckedSection:
        """
        :param repository: The repository the section reads.
        :param failure: Why it cannot be read.
        :return: The section, unread for that refusal.
        """
        return cls(f"{repository} cannot be read: {failure.error_message()}")

    @classmethod
    def for_pull_request_state(cls, live_state: LiveState) -> UncheckedSection:
        """
        :param live_state: The item's pull request state, which has nothing to read.
        :return: The section, unread for that state.
        """
        return cls(f"pull request: {live_state.display_label}")

    @property
    def verdict(self) -> BriefVerdict:
        return BriefVerdict.NOT_FULLY_CHECKED

    def to_json(self) -> dict[str, str]:
        return {"not_checked": str(self.reason)}


# %% where live state is read from


class ConflictSource(ABC):
    """
    Where the paths a pull request conflicts in are found.
    """

    @abstractmethod
    def probes(self, repository: Repository) -> bool:
        """
        :param repository: The repository a pull request is on.
        :return: Whether its branches can be merged here.
        """

    @abstractmethod
    def conflicting_paths(self, base: str, head: str) -> tuple[str, ...]:
        """
        :param base: The branch merged into.
        :param head: The branch merged.
        :return: Every path merging *head* into *base* conflicts in, sorted.
        """


@dataclass(frozen=True)
class MergeProbeConflicts(ConflictSource):
    """
    Conflicts found by a merge probe of both branches, freshly fetched from one remote.
    """

    project_root: Path
    """
    The checkout to fetch into.
    """

    remote: str = "origin"
    """
    The remote both branches are fetched from.
    """

    def probes(self, repository: Repository) -> bool:
        return (
            Repository.from_configured_remote(
                GitCommandRunner(self.project_root), self.remote
            )
            == repository
        )

    def conflicting_paths(self, base: str, head: str) -> tuple[str, ...]:
        return (
            MergeProbe(self.remote, self.remote, base, head)
            .run(self.project_root)
            .conflicting_paths
        )


@dataclass(frozen=True)
class LiveStateSources:
    """
    Where an item's live state is read from.
    """

    pull_requests: PullRequestSource
    """
    The pull requests' state, and which repositories can be read.
    """

    client: GitHubReader
    """
    How review state and tracking-issue comments are read.
    """

    conflicts: ConflictSource
    """
    Where the item's conflicts are found.
    """

    reads_review_state: bool
    """
    Whether checks and review threads can be read here.
    """

    @classmethod
    def from_environment(cls, project_root: Path) -> LiveStateSources:
        """
        :param project_root: The checkout the item's branches are fetched into.
        :return: Sources reading GitHub with the environment's credential, never a
            fork's upstream, nor a pull request's checks apart from its review state,
            nor a pull request the item does not name.
        """
        pull_requests = GitHubPullRequestSource.from_environment(
            reads_check_states=False,
            reads_upstream_pull_requests=False,
            lists_pull_requests=False,
        )
        return cls(
            pull_requests=pull_requests,
            client=pull_requests.client,
            conflicts=MergeProbeConflicts(project_root),
            reads_review_state=ClaudeCodeVariable.REMOTE.is_true(),
        )


@dataclass(frozen=True)
class ItemLiveContext:
    """
    One plan item, with what its sections share once read.
    """

    manifest: PlanManifest
    """
    The plan the item belongs to.
    """

    item: PlanItem
    """
    The item whose live state is read.
    """

    sources: LiveStateSources
    """
    Where its live state is read from.
    """

    @cached_property
    def repository(self) -> Repository:
        """
        The repository the item's pull request is on.
        """
        return self.manifest.repository_of(self.item)

    @cached_property
    def pull_request_reference(self) -> PullRequestReference | None:
        """
        The item's pull request, if it has one.
        """
        if self.item.pull_request_number is None:
            return None
        return PullRequestReference(self.repository, self.item.pull_request_number)

    @cached_property
    def live_pull_requests(self) -> LivePullRequests:
        """
        What was read of the item's pull request.
        """
        references = (
            [self.pull_request_reference] if self.pull_request_reference else []
        )
        return self.sources.pull_requests.live_pull_requests_of(references)

    @cached_property
    def live_state(self) -> LiveState:
        """
        Where the item's pull request stands.
        """
        return LiveState.classify(
            self.item.pull_request_number,
            str(self.repository),
            self.live_pull_requests,
        )

    @cached_property
    def pull_request(self) -> PullRequestRecord:
        """
        The item's pull request, once :attr:`live_state` says it exists.
        """
        return self.live_pull_requests.pull_requests_by_repository[
            str(self.repository)
        ][str(self.item.pull_request_number)]

    @cached_property
    def review_state(self) -> UpstreamPullRequestSnapshot:
        """
        The checks and review threads of the item's pull request, once it is open.
        """
        return RestPullRequestReader(
            self.sources.client, self.repository, self.repository.owner
        ).read_current_state(self.item.pull_request_number)

    def unreadable(self, repository: Repository) -> UncheckedSection | None:
        """
        :param repository: A repository a section reads.
        :return: The section unread for the refusal of *repository*, or ``None`` when it
            can be read.
        """
        failure = self.sources.pull_requests.read_failure_of(repository)
        if failure is None:
            return None
        return UncheckedSection.unreadable(repository, failure)


# %% the sections


class LiveStateKey(StrEnum):
    """
    The keys the live state adds to a brief.
    """

    VERDICT = "verdict"
    """
    What the live state comes to, as one :class:`BriefVerdict`.
    """

    PULL_REQUEST = "pull_request"
    """
    Where the item's pull request stands.
    """

    CHECKS = "checks"
    """
    The checks on the pull request's head that hold it back.
    """

    UNRESOLVED_THREADS = "unresolved_threads"
    """
    The pull request's review threads nobody resolved.
    """

    CONFLICTS = "conflicts"
    """
    The paths the pull request conflicts in with its base.
    """

    TRACKING_ISSUE_MENTIONS = "tracking_issue_mentions"
    """
    The tracking-issue comments naming the item, newest first.
    """

    UPSTREAM = "upstream"
    """
    The state of the fork's upstream pull request.
    """


class LiveStateSection(ABC):
    """
    One part of an item's live state, read on its own.
    """

    @classproperty
    @abstractmethod
    def key(cls) -> LiveStateKey:
        """
        The key the section is printed under.
        """

    @classproperty
    def findings_need_attention(cls) -> bool:
        """
        Whether what the section finds is something to act on.
        """
        return True

    def unchecked(self, context: ItemLiveContext) -> UncheckedSection | None:
        """
        :param context: The item.
        :return: Why the section cannot be read for it, or ``None`` when it can.
        """
        return None

    @abstractmethod
    def findings(self, context: ItemLiveContext) -> list[str]:
        """
        :param context: The item, whose section can be read.
        :return: What the section found, most relevant first.
        """

    @classmethod
    def every_section(cls) -> list[LiveStateSection]:
        """
        :return: One of every concrete section below this class, in the order they are
            defined.
        """
        if not isabstract(cls):
            return [cls()]
        return [
            section
            for subclass in cls.__subclasses__()
            for section in subclass.every_section()
        ]

    def read(self, context: ItemLiveContext) -> SectionReading:
        """
        :param context: The item.
        :return: What the section found, or why it was not checked.
        """
        unchecked = self.unchecked(context)
        if unchecked is not None:
            return unchecked
        return CheckedSection(self.findings(context), self.findings_need_attention)


class OpenPullRequestSection(LiveStateSection, ABC):
    """
    A section read off the item's pull request while it is open.
    """

    def unchecked(self, context: ItemLiveContext) -> UncheckedSection | None:
        """
        See :meth:`LiveStateSection.unchecked`: unread unless the pull request is open.
        """
        if context.live_state is LiveState.REPOSITORY_UNREADABLE:
            return context.unreadable(context.repository)
        if context.live_state not in {LiveState.OPEN_DRAFT, LiveState.OPEN_READY}:
            return UncheckedSection.for_pull_request_state(context.live_state)
        return None


class ReviewStateSection(OpenPullRequestSection, ABC):
    """
    A section read off the open pull request's review state.
    """

    def unchecked(self, context: ItemLiveContext) -> UncheckedSection | None:
        """
        See :meth:`OpenPullRequestSection.unchecked`: also unread where review state
        cannot be read.
        """
        unchecked = super().unchecked(context)
        if unchecked is not None or context.sources.reads_review_state:
            return unchecked
        return UncheckedSection(UncheckedReason.OUTSIDE_CLOUD_SESSION)


class ChecksSection(ReviewStateSection):
    """
    The checks on the pull request's head commit that hold it back.
    """

    @classproperty
    def key(cls) -> LiveStateKey:
        return LiveStateKey.CHECKS

    def findings(self, context: ItemLiveContext) -> list[str]:
        checks = context.review_state.checks
        if checks is None:
            return []
        return [self.describe(check) for check in checks.holding_back]

    @staticmethod
    def describe(check: CheckResult) -> str:
        """
        :param check: A check that did not succeed.
        :return: Its name and where it stands.
        """
        return f"{check.name}: {check.outcome}"


class UnresolvedThreadsSection(ReviewStateSection):
    """
    The pull request's review threads nobody resolved.
    """

    @classproperty
    def key(cls) -> LiveStateKey:
        return LiveStateKey.UNRESOLVED_THREADS

    def findings(self, context: ItemLiveContext) -> list[str]:
        return [
            self.describe(thread) for thread in context.review_state.unresolved_threads
        ]

    @staticmethod
    def describe(thread: ReviewThread) -> str:
        """
        :param thread: An unresolved thread.
        :return: Where it is, and what its first comment says when it has one.
        """
        if not thread.comments:
            return thread.location
        return f"{thread.location}: {thread.comments[0].body}"


class ConflictsSection(OpenPullRequestSection):
    """
    The paths the pull request conflicts in with its base.
    """

    @classproperty
    def key(cls) -> LiveStateKey:
        return LiveStateKey.CONFLICTS

    def unchecked(self, context: ItemLiveContext) -> UncheckedSection | None:
        """
        See :meth:`OpenPullRequestSection.unchecked`: also unread while either branch
        is unknown.
        """
        unchecked = super().unchecked(context)
        if unchecked is not None:
            return unchecked
        if context.pull_request.base is None or context.item.branch is None:
            return UncheckedSection(UncheckedReason.BRANCHES_UNKNOWN)
        if not context.sources.conflicts.probes(context.repository):
            return UncheckedSection(UncheckedReason.REPOSITORY_NOT_CHECKED_OUT)
        return None

    def findings(self, context: ItemLiveContext) -> list[str]:
        return list(
            context.sources.conflicts.conflicting_paths(
                context.pull_request.base, context.item.branch
            )
        )


class TrackingIssueMentionsSection(LiveStateSection):
    """
    The plan's tracking-issue comments that name the item, newest first.
    """

    @classproperty
    def key(cls) -> LiveStateKey:
        return LiveStateKey.TRACKING_ISSUE_MENTIONS

    @classproperty
    def findings_need_attention(cls) -> bool:
        """
        See :attr:`LiveStateSection.findings_need_attention`: a comment is something to
        know.
        """
        return False

    def unchecked(self, context: ItemLiveContext) -> UncheckedSection | None:
        """
        See :meth:`LiveStateSection.unchecked`: unread without a tracking issue, or
        where its repository cannot be read.
        """
        if context.manifest.content.get(ManifestKey.TRACKING_ISSUE.key) is None:
            return UncheckedSection(UncheckedReason.NO_TRACKING_ISSUE)
        return context.unreadable(context.manifest.default_repository)

    def findings(self, context: ItemLiveContext) -> list[str]:
        repository = context.manifest.default_repository
        comments = [
            PostedIssueComment.from_json(entry)
            for entry in context.sources.client.get_entries(
                repository.issue_comments_path(
                    context.manifest.content[ManifestKey.TRACKING_ISSUE.key]
                )
            )
        ]
        name = self.naming(context.item.identifier).compiled()
        return [
            self.describe(comment)
            for comment in reversed(comments)
            if name.search(comment.body)
        ]

    @staticmethod
    def naming(identifier: str) -> RegularExpression:
        """
        :param identifier: An item's id.
        :return: The id, standing as a whole name rather than inside a longer one.
        """
        name_character = CharacterSet.any_of(CharacterClass.WORD_CHARACTER, "-")
        return RegularExpression.sequence(
            RegularExpression.negative_lookbehind(name_character),
            RegularExpression.literal(identifier),
            RegularExpression.negative_lookahead(name_character),
        )

    @staticmethod
    def describe(comment: PostedIssueComment) -> str:
        """
        :param comment: A comment naming the item.
        :return: When and by whom it was posted, and how it starts.
        """
        posted_on = datetime.fromisoformat(comment.created_at).date()
        return f"{posted_on} {comment.author_login}: {comment.body}"


class UpstreamSection(LiveStateSection):
    """
    The fork's upstream pull request, of which nothing is ever read directly.
    """

    @classproperty
    def key(cls) -> LiveStateKey:
        return LiveStateKey.UPSTREAM

    def unchecked(self, context: ItemLiveContext) -> UncheckedSection | None:
        """
        See :meth:`LiveStateSection.unchecked`: unread for a fork, whose upstream is
        never read, or where the repository cannot be read.
        """
        unreadable = context.unreadable(context.repository)
        if unreadable is not None:
            return unreadable
        if context.sources.pull_requests.fork_lineage_of(context.repository) is None:
            return None
        return UncheckedSection(UncheckedReason.UPSTREAM_NOT_MIRRORED)

    def findings(self, context: ItemLiveContext) -> list[str]:
        return []


# %% the whole live state


@dataclass(frozen=True)
class PullRequestStanding:
    """
    An item's pull request, if it has one, and where it stands.
    """

    reference: PullRequestReference | None
    """
    The item's pull request, if it has one.
    """

    state: LiveState
    """
    Where the item's pull request stands.
    """

    @property
    def summary(self) -> str:
        """
        Where the pull request stands, then its page when it has one.
        """
        if self.reference is None:
            return self.state.display_label
        return f"{self.state.display_label}, {self.reference.url}"


@dataclass(frozen=True)
class ItemLiveState:
    """
    Every section of one item's live state, as read.
    """

    pull_request: PullRequestStanding
    """
    The item's pull request and where it stands.
    """

    readings: dict[LiveStateKey, SectionReading]
    """
    What each section found, or why it was not checked, in the order printed.
    """

    @classmethod
    def read(
        cls, manifest: PlanManifest, item: PlanItem, sources: LiveStateSources
    ) -> ItemLiveState:
        """
        :param manifest: The plan the item belongs to.
        :param item: The item.
        :param sources: Where its live state is read from.
        :return: Every section, read.
        """
        context = ItemLiveContext(manifest, item, sources)
        return cls(
            pull_request=PullRequestStanding(
                context.pull_request_reference, context.live_state
            ),
            readings={
                section.key: section.read(context)
                for section in LiveStateSection.every_section()
            },
        )

    @property
    def verdict(self) -> BriefVerdict:
        """
        The worst verdict of any section: never clean while one was not checked.
        """
        return BriefVerdict.worst_of(
            reading.verdict for reading in self.readings.values()
        )

    def to_json(self) -> dict[str, Any]:
        """
        :return: The verdict, the pull request's state, then every section.
        """
        return {
            LiveStateKey.VERDICT.value: self.verdict.value,
            LiveStateKey.PULL_REQUEST.value: self.pull_request.summary,
            **{key.value: reading.to_json() for key, reading in self.readings.items()},
        }
