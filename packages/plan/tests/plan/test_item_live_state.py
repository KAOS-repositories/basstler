"""
Tests for basstler.plan.item_live_state: what an item's brief reads live, and how it says
what it could not read.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest

from basstler.github.client import HttpMethod
from basstler.github.credential import CredentialProvider
from basstler.github.exceptions import GitHubRequestFailed
from basstler.github.issue import PostedIssueComment
from basstler.github.pull_request_state import (
    ForkLineage,
    LiveState,
    PullRequestRecord,
)
from basstler.github.repository import Repository
from basstler.github.states import RestPullRequestState
from basstler.plan.item_live_state import (
    BriefVerdict,
    CheckedSection,
    ChecksSection,
    ConflictSource,
    ItemLiveState,
    LiveStateKey,
    LiveStateSection,
    LiveStateSources,
    MergeProbeConflicts,
    PullRequestStanding,
    TrackingIssueMentionsSection,
    UncheckedReason,
    UncheckedSection,
    UnresolvedThreadsSection,
)
from basstler.plan.model import ManifestKey, PlanItem, PlanManifest
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.constants.stack import RemoteName, StackBranch
from basstler_testing.fork_checkout import ForkCheckout
from basstler_testing.recorded_pull_requests import RecordedPullRequestSource
from basstler_testing.scratch_repository import ScratchRepository
from basstler_testing.upstream_reviews.recorded_rest_pull_request import (
    NUMBER,
    PULL_REQUEST,
    UPSTREAM,
    make_reader,
    pull_request_responses,
)
from basstler_testing.upstream_reviews.replay import ReplayingRestClient

# %% the item read live

MANIFEST = PlanManifest.from_file(DatasetLocation.BRIEF_PLAN)
"""
The plan the read item belongs to.
"""

ITEM = PlanItem(
    {
        **MANIFEST.item_named("briefed-item").content,
        ManifestKey.REPOSITORY.key: str(UPSTREAM),
        ManifestKey.PULL_REQUEST_NUMBER.key: NUMBER,
    }
)
"""
The item read, whose pull request is the recorded one.
"""

TRACKING_ISSUE_COMMENTS_PATH = MANIFEST.default_repository.issue_comments_path(
    MANIFEST.content[ManifestKey.TRACKING_ISSUE.key]
)
"""
Where the plan's tracking-issue comments are listed.
"""

OPEN_PULL_REQUEST = PullRequestRecord(state=RestPullRequestState.OPEN, base="main")
"""
The item's pull request, open against ``main``.
"""

REFUSAL = GitHubRequestFailed(
    status=HTTPStatus.FORBIDDEN,
    detail="",
    method=HttpMethod.GET,
    path=f"/{UPSTREAM.api_path}",
    credential_origin=CredentialProvider.CALLER,
)
"""
The refusal of a repository the token is not granted.
"""


@dataclass
class FixedConflicts(ConflictSource):
    """
    Conflicts answered from a fixed list, noting every merge asked about.
    """

    paths: tuple[str, ...] = ()
    """
    The paths every merge conflicts in.
    """

    probed: list[tuple[str, str]] = field(default_factory=list)
    """
    Each base and head asked about, in order.
    """

    probed_repository: Repository = UPSTREAM
    """
    The one repository whose branches can be merged.
    """

    def probes(self, repository: Repository) -> bool:
        return repository == self.probed_repository

    def conflicting_paths(self, base: str, head: str) -> tuple[str, ...]:
        self.probed.append((base, head))
        return self.paths


def comment(body: str, created_at: str) -> dict[str, Any]:
    """
    :param body: What the comment says.
    :param created_at: When it was posted.
    :return: The comment as GitHub lists it.
    """
    return PostedIssueComment(body, "a-maintainer", created_at).to_json()


def sources(
    records: dict | None = None,
    comments: list[dict[str, Any]] | None = None,
    conflicts: ConflictSource | None = None,
    reads_review_state: bool = True,
    pull_requests: RecordedPullRequestSource | None = None,
) -> LiveStateSources:
    """
    :param records: The pull requests that exist; the item's, open, unless given.
    :param comments: The tracking issue's comments; none unless given.
    :param conflicts: Where conflicts are found; none conflict unless given.
    :param reads_review_state: Whether checks and threads can be read.
    :param pull_requests: The pull request source, in place of one over *records*.
    :return: Sources answering from recordings.
    """
    return LiveStateSources(
        pull_requests=pull_requests
        or RecordedPullRequestSource(
            records={PULL_REQUEST: OPEN_PULL_REQUEST} if records is None else records
        ),
        client=ReplayingRestClient(
            {**pull_request_responses(), TRACKING_ISSUE_COMMENTS_PATH: [comments or []]}
        ),
        conflicts=conflicts or FixedConflicts(),
        reads_review_state=reads_review_state,
    )


def read(item: PlanItem = ITEM, **source_options: Any) -> ItemLiveState:
    """
    :param item: The item to read.
    :param source_options: What :func:`sources` is given.
    :return: The item's live state.
    """
    return ItemLiveState.read(MANIFEST, item, sources(**source_options))


# %% the sources read from


def test_the_sources_leave_pull_requests_check_states_unread(tmp_path: Path):
    """
    Readiness needs no check state, and the item's own checks are read with its review
    state, so no pull request's checks are read on their own.
    """
    sources = LiveStateSources.from_environment(tmp_path)

    assert sources.pull_requests.reads_check_states is False


def test_the_sources_read_each_pull_request_on_its_own(tmp_path: Path):
    """
    The brief reads only the pull requests the item names, never a whole repository's.
    """
    sources = LiveStateSources.from_environment(tmp_path)

    assert sources.pull_requests.lists_pull_requests is False


# %% one section's reading


def test_a_section_that_found_nothing_is_clean():
    """
    A section with no findings comes to clean.
    """
    assert CheckedSection([], findings_need_attention=True).verdict is (
        BriefVerdict.CLEAN
    )


def test_a_section_that_found_something_to_act_on_needs_attention():
    """
    A finding to act on makes the section need attention.
    """
    assert CheckedSection(["a.py"], findings_need_attention=True).verdict is (
        BriefVerdict.NEEDS_ATTENTION
    )


def test_a_section_that_found_only_something_to_know_is_clean():
    """
    Findings that are only to know leave the section clean.
    """
    assert CheckedSection(["a comment"], findings_need_attention=False).verdict is (
        BriefVerdict.CLEAN
    )


def test_a_section_shows_its_first_findings_and_counts_the_rest():
    """
    A long list is shown up to its limit, with the rest counted.
    """
    shown_count = CheckedSection.maximum_shown_findings
    findings = [f"finding {number}" for number in range(shown_count + 2)]

    shown = CheckedSection(findings, findings_need_attention=True).to_json()

    assert shown == {"found": [*findings[:shown_count], CheckedSection.hidden_count(2)]}


def test_a_finding_is_shown_as_its_first_line_cut_short():
    """
    A finding is shown as its first line, cut to the limit.
    """
    section = CheckedSection(
        ["x" * (CheckedSection.maximum_finding_length + 10) + "\nsecond line"],
        findings_need_attention=True,
    )

    assert section.to_json() == {
        "found": ["x" * (section.maximum_finding_length - 1) + "…"]
    }


def test_an_unchecked_section_says_why():
    """
    An unchecked section prints its reason.
    """
    section = UncheckedSection(UncheckedReason.NO_TRACKING_ISSUE)

    assert section.to_json() == {"not_checked": UncheckedReason.NO_TRACKING_ISSUE}


# %% the verdict


def test_the_verdict_is_never_clean_while_a_section_is_unchecked():
    """
    One unchecked section keeps an otherwise clean verdict from clean.
    """
    live_state = ItemLiveState(
        pull_request=PullRequestStanding(None, LiveState.NO_PULL_REQUEST),
        readings={
            LiveStateKey.CHECKS: CheckedSection([], findings_need_attention=True),
            LiveStateKey.UPSTREAM: UncheckedSection(
                UncheckedReason.UPSTREAM_NOT_MIRRORED
            ),
        },
    )

    assert live_state.verdict is BriefVerdict.NOT_FULLY_CHECKED


def test_the_verdict_needs_attention_when_any_section_found_something_to_act_on():
    """
    A finding to act on outweighs an unchecked section.
    """
    live_state = ItemLiveState(
        pull_request=PullRequestStanding(None, LiveState.NO_PULL_REQUEST),
        readings={
            LiveStateKey.CONFLICTS: CheckedSection(["a.py"], True),
            LiveStateKey.UPSTREAM: UncheckedSection(
                UncheckedReason.UPSTREAM_NOT_MIRRORED
            ),
        },
    )

    assert live_state.verdict is BriefVerdict.NEEDS_ATTENTION


def test_every_section_checked_and_empty_is_clean():
    """
    Every section checked with nothing found is clean.
    """
    live_state = ItemLiveState(
        pull_request=PullRequestStanding(None, LiveState.NO_PULL_REQUEST),
        readings={LiveStateKey.CONFLICTS: CheckedSection([], True)},
    )

    assert live_state.verdict is BriefVerdict.CLEAN


# %% the item's pull request


def test_an_item_without_a_pull_request_has_its_pull_request_sections_unchecked():
    """
    An item with no pull request has nothing on one to read.
    """
    item = PlanItem(
        {
            key: value
            for key, value in ITEM.content.items()
            if key != ManifestKey.PULL_REQUEST_NUMBER.key
        }
    )

    readings = read(item).readings

    assert {
        key: readings[key]
        for key in (
            LiveStateKey.CHECKS,
            LiveStateKey.UNRESOLVED_THREADS,
            LiveStateKey.CONFLICTS,
        )
    } == dict.fromkeys(
        (
            LiveStateKey.CHECKS,
            LiveStateKey.UNRESOLVED_THREADS,
            LiveStateKey.CONFLICTS,
        ),
        UncheckedSection.for_pull_request_state(LiveState.NO_PULL_REQUEST),
    )


def test_a_merged_pull_request_has_nothing_to_check():
    """
    A merged pull request is not read for conflicts.
    """
    merged = PullRequestRecord(
        state=RestPullRequestState.CLOSED, merged_at=datetime(2026, 1, 1, tzinfo=UTC)
    )

    readings = read(records={PULL_REQUEST: merged}).readings

    assert readings[LiveStateKey.CONFLICTS] == UncheckedSection.for_pull_request_state(
        LiveState.MERGED
    )


def test_an_unreadable_repository_is_named_with_its_refusal():
    """
    A repository the token cannot read is named with GitHub's refusal.
    """
    readings = read(
        pull_requests=RecordedPullRequestSource(read_failures={UPSTREAM: REFUSAL})
    ).readings

    assert readings[LiveStateKey.CHECKS] == UncheckedSection.unreadable(
        UPSTREAM, REFUSAL
    )


def test_every_concrete_section_is_read_once_in_the_order_printed():
    """
    A section is read by defining it: every key but the verdict and the pull request
    names one.
    """
    assert [section.key for section in LiveStateSection.every_section()] == [
        key
        for key in LiveStateKey
        if key not in {LiveStateKey.VERDICT, LiveStateKey.PULL_REQUEST}
    ]


def test_the_live_state_says_where_the_pull_request_stands():
    """
    The live state holds the item's pull request and where it stands.
    """
    live_state = read()

    assert live_state.pull_request == PullRequestStanding(
        PULL_REQUEST, LiveState.OPEN_READY
    )


# %% checks and review threads


def test_the_checks_holding_the_pull_request_back_are_listed():
    """
    The recorded pull request's checks that hold it back are listed.
    """
    snapshot = make_reader(pull_request_responses()).read_current_state(NUMBER)

    assert read().readings[LiveStateKey.CHECKS] == CheckedSection(
        [ChecksSection.describe(check) for check in snapshot.checks.holding_back],
        findings_need_attention=True,
    )


def test_only_unresolved_threads_are_listed():
    """
    Resolved threads are left out.
    """
    snapshot = make_reader(pull_request_responses()).read_current_state(NUMBER)

    assert read().readings[LiveStateKey.UNRESOLVED_THREADS] == CheckedSection(
        [
            UnresolvedThreadsSection.describe(thread)
            for thread in snapshot.unresolved_threads
        ],
        findings_need_attention=True,
    )


@pytest.mark.parametrize("key", [LiveStateKey.CHECKS, LiveStateKey.UNRESOLVED_THREADS])
def test_review_state_outside_a_cloud_session_is_unchecked(key: LiveStateKey):
    """
    Checks and threads are not read where review state cannot be.
    """
    readings = read(reads_review_state=False).readings

    assert readings[key] == UncheckedSection(UncheckedReason.OUTSIDE_CLOUD_SESSION)


def test_conflicts_are_read_outside_a_cloud_session():
    """
    Conflicts need git alone, so they are read anywhere.
    """
    readings = read(reads_review_state=False).readings

    assert readings[LiveStateKey.CONFLICTS] == CheckedSection([], True)


# %% conflicts


def test_the_conflicting_paths_are_listed():
    """
    Each conflicting path is a finding.
    """
    conflicts = FixedConflicts(paths=("a.py", "b.py"))

    readings = read(conflicts=conflicts).readings

    assert readings[LiveStateKey.CONFLICTS] == CheckedSection(
        list(conflicts.paths), True
    )


def test_the_item_branch_is_merged_into_its_pull_requests_base():
    """
    The probe merges the item's branch into its pull request's base.
    """
    conflicts = FixedConflicts()

    read(conflicts=conflicts)

    assert conflicts.probed == [
        (OPEN_PULL_REQUEST.base, ITEM.content[ManifestKey.BRANCH.key])
    ]


def test_a_pull_request_without_a_known_base_has_its_conflicts_unchecked():
    """
    Without a base branch there is nothing to merge into.
    """
    readings = read(
        records={PULL_REQUEST: PullRequestRecord(state=RestPullRequestState.OPEN)}
    ).readings

    assert readings[LiveStateKey.CONFLICTS] == UncheckedSection(
        UncheckedReason.BRANCHES_UNKNOWN
    )


def test_a_merge_probe_names_the_paths_both_branches_changed(
    fork_checkout: ForkCheckout,
):
    """
    The git-backed source reports the paths both branches rewrote.
    """
    shared_file = fork_checkout.own_file(StackBranch.BASE)
    fork_checkout.commit_on(StackBranch.BASE, shared_file, "the base's line\n")
    fork_checkout.branch_from(StackBranch.FEATURE, f"{StackBranch.BASE}~1")
    fork_checkout.commit_on(StackBranch.FEATURE, shared_file, "the feature's line\n")

    paths = MergeProbeConflicts(
        fork_checkout.project_root, RemoteName.ORIGIN
    ).conflicting_paths(StackBranch.BASE, StackBranch.FEATURE)

    assert paths == (shared_file,)


def test_a_pull_request_on_another_repository_has_its_conflicts_unchecked():
    """
    Only the checkout's own repository has branches to merge.
    """
    conflicts = FixedConflicts(probed_repository=MANIFEST.default_repository)

    readings = read(conflicts=conflicts).readings

    assert readings[LiveStateKey.CONFLICTS] == UncheckedSection(
        UncheckedReason.REPOSITORY_NOT_CHECKED_OUT
    )


@pytest.mark.parametrize(
    ("remote_repository", "probes"),
    [(UPSTREAM, True), (MANIFEST.default_repository, False)],
)
def test_a_merge_probe_merges_only_the_branches_of_its_remotes_repository(
    scratch_repository: ScratchRepository, remote_repository: Repository, probes: bool
):
    """
    The git-backed source probes the repository its remote names, and no other.
    """
    scratch_repository.add_remote(RemoteName.ORIGIN, remote_repository.clone_url)

    source = MergeProbeConflicts(scratch_repository.project_root, RemoteName.ORIGIN)

    assert source.probes(UPSTREAM) is probes


def test_a_thread_without_comments_is_described_by_its_location():
    """
    A thread whose comments were not read is still listed, by where it is.
    """
    thread = make_reader(pull_request_responses()).read_current_state(NUMBER).threads[0]
    bare = replace(thread, comments=[])

    assert UnresolvedThreadsSection.describe(bare) == thread.location


# %% tracking-issue comments


@pytest.mark.parametrize(
    ("body", "names_the_item"),
    [
        (f"Structural change: `{ITEM.identifier}` now depends on x.", True),
        (f"Moved {MANIFEST.identifier}/{ITEM.identifier} to another plan.", True),
        (f"Added {ITEM.identifier}s, a different item.", False),
        (f"Added other-{ITEM.identifier}, a different item.", False),
        ("Nothing about it.", False),
    ],
)
def test_a_comment_names_the_item_only_by_its_whole_id(body: str, names_the_item: bool):
    """
    An id inside a longer name does not name the item.
    """
    pattern = TrackingIssueMentionsSection.naming(ITEM.identifier).compiled()

    assert (pattern.search(body) is not None) is names_the_item


def test_the_comments_naming_the_item_are_listed_newest_first():
    """
    Comments naming the item are listed newest first; others are left out.
    """
    older = comment(f"About {ITEM.identifier}.", "2026-11-01T10:00:00Z")
    unrelated = comment("About something else.", "2026-11-02T10:00:00Z")
    newer = comment(f"Again about {ITEM.identifier}.", "2026-11-03T10:00:00Z")

    readings = read(comments=[older, unrelated, newer]).readings

    assert readings[LiveStateKey.TRACKING_ISSUE_MENTIONS] == CheckedSection(
        [
            TrackingIssueMentionsSection.describe(PostedIssueComment.from_json(entry))
            for entry in (newer, older)
        ],
        findings_need_attention=False,
    )


def test_a_plan_without_a_tracking_issue_has_no_comments_checked():
    """
    A plan without a tracking issue has no comments to read.
    """
    manifest = PlanManifest(
        {
            key: value
            for key, value in MANIFEST.content.items()
            if key != ManifestKey.TRACKING_ISSUE.key
        }
    )

    live_state = ItemLiveState.read(manifest, ITEM, sources())

    assert live_state.readings[
        LiveStateKey.TRACKING_ISSUE_MENTIONS
    ] == UncheckedSection(UncheckedReason.NO_TRACKING_ISSUE)


# %% the upstream


def test_a_repository_that_is_no_fork_has_no_upstream_to_check():
    """
    A repository that is no fork has no upstream, which is clean.
    """
    assert read().readings[LiveStateKey.UPSTREAM] == CheckedSection([], True)


def test_a_forks_upstream_is_unchecked_until_it_is_mirrored():
    """
    A fork's upstream is never read, so it stays unchecked.
    """
    pull_requests = RecordedPullRequestSource(
        records={PULL_REQUEST: OPEN_PULL_REQUEST},
        fork_lineages={
            UPSTREAM: ForkLineage(Repository("upstream-owner", "repo"), "main", "main")
        },
    )

    readings = read(pull_requests=pull_requests).readings

    assert readings[LiveStateKey.UPSTREAM] == UncheckedSection(
        UncheckedReason.UPSTREAM_NOT_MIRRORED
    )


# %% the printed form


def test_the_live_state_prints_its_verdict_and_every_section():
    """
    The printed live state holds its verdict, pull request and sections.
    """
    live_state = read()

    assert live_state.to_json() == {
        LiveStateKey.VERDICT: live_state.verdict,
        LiveStateKey.PULL_REQUEST: live_state.pull_request.summary,
        **{key: reading.to_json() for key, reading in live_state.readings.items()},
    }
