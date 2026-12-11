"""
Restacking a stack: rebasing each branch onto what it builds on with
``git rebase --update-refs``, publishing every moved branch under a lease, and
retargeting each pull request whose base landed.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Any

from basstler.git.branch import Branch
from basstler.git.commands import GitCommandFailed, GitCommandRunner
from basstler.git.commit import GitCommit
from basstler.git.remote import Remote
from basstler.git.remote_branch import RemoteBranch
from basstler.git.worktree import DetachedCheckout, ScratchWorktree
from basstler.github.client import GitHubWriter
from basstler.github.pull_request import PullRequestBase
from basstler.github.repository import PullRequestReference, Repository
from basstler.json_model import JSONSerializable
from basstler.pull_request_stack.model import PullRequestStack, StackedPullRequest

# %% what became of each branch


class BranchRestackOutcome(StrEnum):
    """
    What a restack did with one branch of the stack.
    """

    RESTACKED = "restacked"
    """
    Rebased onto what it builds on and published.
    """

    ALREADY_CURRENT = "already-current"
    """
    Already held what it builds on, so nothing changed.
    """

    CONFLICTS = "conflicts"
    """
    A commit of its own conflicts with what it builds on; it is left as published.
    """

    BLOCKED_BY_BRANCH_BELOW = "blocked-by-branch-below"
    """
    A branch it builds on was not restacked, so it is left as published.
    """

    LOCAL_COMMITS_UNPUBLISHED = "local-commits-unpublished"
    """
    The checkout's copy holds commits the published branch lacks, so it is left alone.
    """

    PUSH_REFUSED = "push-refused"
    """
    Rebased, but the remote refused the push publishing the stack, so nothing is.
    """


class RestackResult(ABC):
    """
    What a restack left behind, for one branch or for a whole stack.
    """

    @property
    @abstractmethod
    def needs_attention(self) -> bool:
        """
        Whether a branch was left behind what it builds on.
        """


@dataclass(frozen=True)
class BranchRestack(RestackResult, JSONSerializable):
    """
    What a restack did with the branch of one pull request, and why.
    """

    pull_request: StackedPullRequest
    """
    The pull request whose head branch was restacked.
    """

    outcome: BranchRestackOutcome
    """
    What became of its branch.
    """

    conflicting_paths: tuple[PurePosixPath, ...] = ()
    """
    The files its conflicting commit left unmerged, for :attr:`BranchRestackOutcome.CONFLICTS`.
    """

    blocking_branch: Branch[Repository] | None = None
    """
    The branch below it that was not restacked, for
    :attr:`BranchRestackOutcome.BLOCKED_BY_BRANCH_BELOW`.
    """

    retargeted_base: Branch[Repository] | None = None
    """
    The branch its pull request was retargeted onto because its base landed.
    """

    refusal: str = ""
    """
    What the remote said refusing the push, for :attr:`BranchRestackOutcome.PUSH_REFUSED`.
    """

    @property
    def needs_attention(self) -> bool:
        return self.outcome not in (
            BranchRestackOutcome.RESTACKED,
            BranchRestackOutcome.ALREADY_CURRENT,
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "branch": self.pull_request.role_taker.head.name,
            "pull_request_number": self.pull_request.role_taker.number,
            "outcome": self.outcome.value,
            "conflicting_paths": [path.as_posix() for path in self.conflicting_paths],
            "blocking_branch": self.blocking_branch and self.blocking_branch.name,
            "retargeted_base": self.retargeted_base and self.retargeted_base.name,
            "refusal": self.refusal,
        }


@dataclass(frozen=True)
class RestackReport(RestackResult, JSONSerializable):
    """
    What a restack did with every branch of one stack.
    """

    root: Branch[Repository]
    """
    The branch the stack builds on.
    """

    branches: tuple[BranchRestack, ...]
    """
    Each branch's outcome, each after the branch it builds on.
    """

    @property
    def needs_attention(self) -> bool:
        return any(branch.needs_attention for branch in self.branches)

    def to_json(self) -> dict[str, Any]:
        return {
            "root": self.root.name,
            "branches": [branch.to_json() for branch in self.branches],
        }


# %% a chain of branches rebased at once


@dataclass(frozen=True)
class RebasedChain:
    """
    Branches rebased by one ``git rebase --update-refs``: each the parent of the next.
    """

    pull_requests: tuple[StackedPullRequest, ...]
    """
    The chain's pull requests, bottom first.
    """

    onto: GitCommit
    """
    The commit the bottom branch is rebased onto.
    """

    work_start: GitCommit
    """
    The commit the bottom branch's own work follows.
    """


@dataclass(frozen=True)
class RebaseConflict:
    """
    Where a rebase stopped on a conflict.
    """

    commit: GitCommit
    """
    The commit whose replay conflicted.
    """

    paths: tuple[PurePosixPath, ...]
    """
    The files it left unmerged.
    """


class RebaseState(StrEnum):
    """
    The references git keeps while a rebase is stopped.
    """

    STOPPED_AT = "REBASE_HEAD"
    """
    The commit the rebase stopped replaying.
    """


# %% the restack


@dataclass
class StackRestack:
    """
    Restacks one stack from the checkout :attr:`remote` is reached from: every branch is
    rebased onto what it builds on in a worktree of its own, and only what moved is
    published.
    """

    stack: PullRequestStack
    """
    The stack to restack.
    """

    remote: Remote
    """
    The remote holding the stack's branches, which they are fetched from and pushed to;
    its checkout is left on its branch and with its files.
    """

    client: GitHubWriter
    """
    The client retargeting pull requests whose base landed.
    """

    published: dict[str, GitCommit] = field(default_factory=dict)
    """
    The commit each branch of the stack is published at, as fetched, by branch name.
    """

    local_before: dict[str, GitCommit | None] = field(default_factory=dict)
    """
    The commit the checkout's copy of each branch was at, ``None`` where it had none, by
    branch name.
    """

    outcomes: dict[str, BranchRestack] = field(default_factory=dict)
    """
    The outcome of each branch concluded so far, by branch name.
    """

    rebased_tips: dict[str, GitCommit] = field(default_factory=dict)
    """
    The commit each branch rebased without conflict is at now, by branch name.
    """

    def run(self) -> RestackReport:
        """
        :return: What became of every branch of the stack.
        """
        self._fetch()
        with (
            DetachedCheckout.of(self.remote.git),
            ScratchWorktree.added_to(self.remote.git) as worktree,
        ):
            self._set_local_branches_to_published()
            for pull_request in self.stack.pull_requests:
                if pull_request.role_taker.head.name not in self.outcomes:
                    self._restack_chain(worktree, self._chain_from(pull_request))
            self._publish()
            self._restore_local_branches_not_published()
        self._retarget_landed_bases()
        return RestackReport(
            self.stack.root,
            tuple(
                self.outcomes[pull_request.role_taker.head.name]
                for pull_request in self.stack.pull_requests
            ),
        )

    # %% reading what is published

    def _fetched(self, branch: Branch[Repository]) -> RemoteBranch[Remote]:
        """
        :param branch: A branch of the stack, or its root.
        :return: The same branch of :attr:`remote`, whose fetch keeps it locally.
        """
        return RemoteBranch(self.remote, branch.name)

    def _fetch(self) -> None:
        """
        Fetch the root, every branch of the stack and the head of every landed base a
        branch's work follows, then read where each branch is published and kept locally.
        """
        git = self.remote.git
        branches = (
            self.stack.root,
            *(
                pull_request.role_taker.head
                for pull_request in self.stack.pull_requests
            ),
        )
        landed_heads = {
            PullRequestReference(
                self.stack.repository, pull_request.landed_bases[0].number
            ).head_reference
            for pull_request in self.stack.pull_requests
            if pull_request.landed_bases
        }
        git.fetch(
            self.remote.location,
            "--no-tags",
            *(
                f"+{branch.reference}:{self._fetched(branch).local_reference}"
                for branch in branches
            ),
            *sorted(landed_heads),
        )
        for pull_request in self.stack.pull_requests:
            head = pull_request.role_taker.head
            self.published[head.name] = GitCommit(
                git.commit_at(self._fetched(head).local_reference)
            )
            local = git.local_commit(head.name)
            self.local_before[head.name] = GitCommit(local) if local else None

    def _set_local_branches_to_published(self) -> None:
        """
        Put every branch's local copy where it is published, except a copy holding
        commits the published branch lacks: that branch and those above it are concluded.
        """
        git = self.remote.git
        for pull_request in self.stack.pull_requests:
            head = pull_request.role_taker.head
            published = self.published[head.name]
            local = self.local_before[head.name]
            if local is None or git.contains(local.object_hash, published.object_hash):
                git.restore_branch(head.name, published.object_hash)
                continue
            self.outcomes[head.name] = BranchRestack(
                pull_request, BranchRestackOutcome.LOCAL_COMMITS_UNPUBLISHED
            )
            self._block_above(head.branch, head.branch)

    # %% rebasing

    def _chain_from(self, bottom: StackedPullRequest) -> RebasedChain:
        """
        :param bottom: A pull request whose parent is the root or was rebased.
        :return: It and, while the top has a child published on top of its published
            commit, that child.
        """
        git = self.remote.git
        chain = [bottom]
        while children := [
            child
            for child in self.stack.children_of(chain[-1].role_taker.head.branch)
            if child.role_taker.head.name not in self.outcomes
            and child.work_start is None
            and git.contains(
                self.published[chain[-1].role_taker.head.name].object_hash,
                self.published[child.role_taker.head.name].object_hash,
            )
        ]:
            chain.append(children[0])
        parent = bottom.parent
        if self.stack.tracks(parent):
            onto = self.rebased_tips[parent.name]
            parent_published = self.published[parent.name]
        else:
            onto = parent_published = GitCommit(
                git.commit_at(self._fetched(parent).local_reference)
            )
        return RebasedChain(tuple(chain), onto, bottom.work_start or parent_published)

    def _restack_chain(self, worktree: GitCommandRunner, chain: RebasedChain) -> None:
        """
        Rebase a chain; on a conflict, conclude the branch whose commit conflicts and
        those above it, and rebase the part of the chain below it again.

        :param worktree: The worktree the rebases run in.
        :param chain: The branches to rebase.
        """
        while chain.pull_requests:
            conflict = self._rebase(worktree, chain)
            if conflict is None:
                for pull_request in chain.pull_requests:
                    self._conclude_rebased(pull_request)
                return
            index, conflicting = next(
                (index, pull_request)
                for index, pull_request in enumerate(chain.pull_requests)
                if self.remote.git.contains(
                    conflict.commit.object_hash,
                    self.published[pull_request.role_taker.head.name].object_hash,
                )
            )
            head = conflicting.role_taker.head
            self.outcomes[head.name] = BranchRestack(
                conflicting,
                BranchRestackOutcome.CONFLICTS,
                conflicting_paths=conflict.paths,
            )
            self._block_above(head.branch, head.branch)
            chain = replace(chain, pull_requests=chain.pull_requests[:index])

    def _rebase(
        self, worktree: GitCommandRunner, chain: RebasedChain
    ) -> RebaseConflict | None:
        """
        Rebase the chain's top with ``--update-refs``, then put back every other local
        branch it moved; a conflicting rebase is aborted and moves nothing.

        :param worktree: The worktree the rebase runs in.
        :param chain: The branches to rebase.
        :return: The conflict that stopped the rebase, ``None`` when it finished.
        :raises GitCommandFailed: If the rebase fails without a conflict.
        """
        before = self._branch_heads()
        rebase = worktree.attempt(
            "rebase",
            "--update-refs",
            "--empty=drop",
            "--onto",
            chain.onto.object_hash,
            chain.work_start.object_hash,
            chain.pull_requests[-1].role_taker.head.name,
        )
        if rebase.succeeded:
            self._restore_branch_heads(before, kept=chain.pull_requests)
            return None
        paths = tuple(PurePosixPath(path) for path in worktree.unmerged_paths())
        stopped_at = worktree.commit_or_none(RebaseState.STOPPED_AT)
        worktree.attempt("rebase", "--abort")
        self._restore_branch_heads(before, kept=())
        if paths and stopped_at is not None:
            return RebaseConflict(GitCommit(stopped_at), paths)
        raise GitCommandFailed(
            status=rebase.exit_status,
            detail=rebase.error_output,
            arguments=rebase.arguments,
        )

    def _branch_heads(self) -> dict[str, str]:
        """
        :return: The object hash of the commit every local branch is at, by its full
            reference.
        """
        listed = self.remote.git.run(
            "for-each-ref", "--format=%(refname) %(objectname)", Branch.namespace
        )
        return dict(line.split(" ", 1) for line in listed.splitlines())

    def _restore_branch_heads(
        self, before: dict[str, str], kept: tuple[StackedPullRequest, ...]
    ) -> None:
        """
        Put every local branch a rebase moved back where it was, except *kept*'s.

        :param before: The object hash every local branch was at before the rebase.
        :param kept: The pull requests whose branches the rebase was meant to move.
        """
        kept_references = {
            pull_request.role_taker.head.reference for pull_request in kept
        }
        for reference, commit in self._branch_heads().items():
            if reference not in kept_references and before.get(reference) != commit:
                self.remote.git.run("update-ref", reference, before[reference])

    def _conclude_rebased(self, pull_request: StackedPullRequest) -> None:
        """
        :param pull_request: A pull request whose branch was rebased without conflict.
        """
        head = pull_request.role_taker.head
        tip = GitCommit(self.remote.git.commit_at(head.reference))
        self.rebased_tips[head.name] = tip
        self.outcomes[head.name] = BranchRestack(
            pull_request,
            BranchRestackOutcome.RESTACKED
            if tip != self.published[head.name]
            else BranchRestackOutcome.ALREADY_CURRENT,
        )

    def _block_above(
        self, branch: Branch[Repository], blocking_branch: Branch[Repository]
    ) -> None:
        """
        Conclude every branch stacked on *branch* not yet concluded as blocked by
        *blocking_branch*.
        """
        for child in self.stack.children_of(branch):
            head = child.role_taker.head
            if head.name in self.outcomes:
                continue
            self.outcomes[head.name] = BranchRestack(
                child,
                BranchRestackOutcome.BLOCKED_BY_BRANCH_BELOW,
                blocking_branch=blocking_branch,
            )
            self._block_above(head.branch, blocking_branch)

    # %% publishing

    def _publish(self) -> None:
        """
        Push every restacked branch in one atomic push, each leased on the commit it was
        fetched at; when the remote refuses, conclude them all refused instead.
        """
        moved = [
            restack.pull_request.role_taker.head
            for restack in self.outcomes.values()
            if restack.outcome is BranchRestackOutcome.RESTACKED
        ]
        if not moved:
            return
        push = self.remote.git.attempt(
            "push",
            "--quiet",
            "--atomic",
            *(
                f"--force-with-lease={head.name}:{self.published[head.name].object_hash}"
                for head in moved
            ),
            self.remote.location,
            *(f"{head.reference}:{head.reference}" for head in moved),
        )
        if push.succeeded:
            return
        for head in moved:
            self.outcomes[head.name] = replace(
                self.outcomes[head.name],
                outcome=BranchRestackOutcome.PUSH_REFUSED,
                refusal=push.error_output,
            )

    def _restore_local_branches_not_published(self) -> None:
        """
        Put the local copy of every branch the restack did not publish back where it was.
        """
        for branch_name, restack in self.outcomes.items():
            if restack.outcome is BranchRestackOutcome.RESTACKED:
                continue
            local = self.local_before[branch_name]
            self.remote.git.restore_branch(
                branch_name, local.object_hash if local else None
            )

    def _retarget_landed_bases(self) -> None:
        """
        Retarget every pull request whose base landed onto the branch it now builds on,
        once its branch builds on it.
        """
        for pull_request in self.stack.pull_requests:
            head = pull_request.role_taker.head
            restack = self.outcomes[head.name]
            if not pull_request.landed_bases or restack.needs_attention:
                continue
            parent = pull_request.parent
            self.client.send(
                PullRequestBase(
                    repository=self.stack.repository,
                    number=pull_request.role_taker.number,
                    base=parent,
                )
            )
            self.outcomes[head.name] = replace(restack, retargeted_base=parent)
