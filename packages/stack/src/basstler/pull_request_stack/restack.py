"""
Restacking a stack: rebasing each branch onto what it builds on with
``git rebase --update-refs``, publishing every moved branch under a lease, and
retargeting each pull request whose base landed.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum

from basstler.git.branch import Branch
from basstler.git.commands import GitCommandFailed, GitCommandRunner
from basstler.git.worktree import DetachedCheckout, ScratchWorktree
from basstler.github.client import GitHubWriter
from basstler.github.pull_request import PullRequestBase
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

    @property
    def needs_attention(self) -> bool:
        """
        :return: Whether the branch was left behind what it builds on.
        """
        return self not in (self.RESTACKED, self.ALREADY_CURRENT)


@dataclass(frozen=True)
class BranchRestack:
    """
    What a restack did with one branch, and why.
    """

    branch: str
    """
    The branch.
    """

    pull_request_number: int
    """
    The number of the pull request opened from it.
    """

    outcome: BranchRestackOutcome
    """
    What became of it.
    """

    conflicting_paths: tuple[str, ...] = ()
    """
    The files its conflicting commit left unmerged, for :attr:`BranchRestackOutcome.CONFLICTS`.
    """

    blocking_branch: str | None = None
    """
    The branch below it that was not restacked, for
    :attr:`BranchRestackOutcome.BLOCKED_BY_BRANCH_BELOW`.
    """

    retargeted_base: str | None = None
    """
    The branch its pull request was retargeted onto because its base landed.
    """

    refusal: str = ""
    """
    What the remote said refusing the push, for :attr:`BranchRestackOutcome.PUSH_REFUSED`.
    """


@dataclass(frozen=True)
class RestackReport:
    """
    What a restack did with every branch of one stack.
    """

    root: str
    """
    The branch the stack builds on.
    """

    branches: tuple[BranchRestack, ...]
    """
    Each branch's outcome, each after the branch it builds on.
    """

    @property
    def needs_attention(self) -> bool:
        """
        :return: Whether any branch was left behind what it builds on.
        """
        return any(branch.outcome.needs_attention for branch in self.branches)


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

    onto: str
    """
    The commit the bottom branch is rebased onto.
    """

    work_start: str
    """
    The commit the bottom branch's own work follows.
    """


@dataclass(frozen=True)
class RebaseConflict:
    """
    Where a rebase stopped on a conflict.
    """

    commit: str
    """
    The commit whose replay conflicted.
    """

    paths: tuple[str, ...]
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
    Restacks one stack from a checkout: every branch is rebased onto what it builds on
    in a worktree of its own, and only what moved is published.
    """

    stack: PullRequestStack
    """
    The stack to restack.
    """

    git: GitCommandRunner
    """
    The invoking checkout, left on its branch and with its files.
    """

    remote: str
    """
    The remote holding the stack's branches, which they are fetched from and pushed to.
    """

    client: GitHubWriter
    """
    The client retargeting pull requests whose base landed.
    """

    published: dict[str, str] = field(default_factory=dict)
    """
    The commit each branch of the stack is published at, as fetched.
    """

    local_before: dict[str, str | None] = field(default_factory=dict)
    """
    The commit the checkout's copy of each branch was at, ``None`` where it had none.
    """

    outcomes: dict[str, BranchRestack] = field(default_factory=dict)
    """
    The outcome of each branch concluded so far.
    """

    rebased_tips: dict[str, str] = field(default_factory=dict)
    """
    The commit each branch rebased without conflict is at now.
    """

    def run(self) -> RestackReport:
        """
        :return: What became of every branch of the stack.
        """
        self._fetch()
        with (
            DetachedCheckout.of(self.git),
            ScratchWorktree.added_to(self.git) as worktree,
        ):
            self._set_local_branches_to_published()
            for pull_request in self.stack.pull_requests:
                if pull_request.branch not in self.outcomes:
                    self._restack_chain(worktree, self._chain_from(pull_request))
            self._publish()
            self._restore_local_branches_not_published()
        self._retarget_landed_bases()
        return RestackReport(
            self.stack.root,
            tuple(
                self.outcomes[pull_request.branch]
                for pull_request in self.stack.pull_requests
            ),
        )

    # %% reading what is published

    def _tracking_reference(self, branch: str) -> str:
        """
        :param branch: A branch of :attr:`remote`.
        :return: Where the fetch keeps it.
        """
        return f"refs/remotes/{self.remote}/{branch}"

    def _fetch(self) -> None:
        """
        Fetch the root, every branch of the stack and the head of every landed base a
        branch's work follows, then read where each branch is published and kept locally.
        """
        branches = (
            self.stack.root,
            *(pull_request.branch for pull_request in self.stack.pull_requests),
        )
        landed_numbers = {
            pull_request.landed_bases[0].number
            for pull_request in self.stack.pull_requests
            if pull_request.landed_bases
        }
        self.git.fetch(
            self.remote,
            "--no-tags",
            *(
                f"+{Branch.namespace}/{branch}:{self._tracking_reference(branch)}"
                for branch in branches
            ),
            *(
                f"+refs/pull/{number}/head:refs/basstler/pull/{number}/head"
                for number in landed_numbers
            ),
        )
        for pull_request in self.stack.pull_requests:
            branch = pull_request.branch
            self.published[branch] = self.git.commit_at(
                self._tracking_reference(branch)
            )
            self.local_before[branch] = self.git.local_commit(branch)

    def _set_local_branches_to_published(self) -> None:
        """
        Put every branch's local copy where it is published, except a copy holding
        commits the published branch lacks: that branch and those above it are concluded.
        """
        for pull_request in self.stack.pull_requests:
            branch = pull_request.branch
            local = self.local_before[branch]
            if local is None or self.git.contains(local, self.published[branch]):
                self.git.restore_branch(branch, self.published[branch])
                continue
            self.outcomes[branch] = BranchRestack(
                branch,
                pull_request.number,
                BranchRestackOutcome.LOCAL_COMMITS_UNPUBLISHED,
            )
            self._block_above(branch, branch)

    # %% rebasing

    def _chain_from(self, bottom: StackedPullRequest) -> RebasedChain:
        """
        :param bottom: A pull request whose parent is the root or was rebased.
        :return: It and, while the top has a child published on top of its published
            commit, that child.
        """
        chain = [bottom]
        while children := [
            child
            for child in self.stack.children_of(chain[-1].branch)
            if child.branch not in self.outcomes
            and child.work_start is None
            and self.git.contains(
                self.published[chain[-1].branch], self.published[child.branch]
            )
        ]:
            chain.append(children[0])
        parent = bottom.parent
        if self.stack.tracks(parent):
            onto, parent_published = self.rebased_tips[parent], self.published[parent]
        else:
            onto = parent_published = self.git.commit_at(
                self._tracking_reference(parent)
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
                if self.git.contains(
                    conflict.commit, self.published[pull_request.branch]
                )
            )
            self.outcomes[conflicting.branch] = BranchRestack(
                conflicting.branch,
                conflicting.number,
                BranchRestackOutcome.CONFLICTS,
                conflicting_paths=conflict.paths,
            )
            self._block_above(conflicting.branch, conflicting.branch)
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
            chain.onto,
            chain.work_start,
            chain.pull_requests[-1].branch,
        )
        if rebase.succeeded:
            self._restore_branch_heads(before, kept=chain.pull_requests)
            return None
        paths = worktree.unmerged_paths()
        stopped_at = worktree.commit_or_none(RebaseState.STOPPED_AT)
        worktree.attempt("rebase", "--abort")
        self._restore_branch_heads(before, kept=())
        if paths and stopped_at is not None:
            return RebaseConflict(stopped_at, paths)
        raise GitCommandFailed(
            status=rebase.exit_status,
            detail=rebase.error_output,
            arguments=rebase.arguments,
        )

    def _branch_heads(self) -> dict[str, str]:
        """
        :return: The commit every local branch is at, by its full reference.
        """
        listed = self.git.run(
            "for-each-ref", "--format=%(refname) %(objectname)", Branch.namespace
        )
        return dict(line.split(" ", 1) for line in listed.splitlines())

    def _restore_branch_heads(
        self, before: dict[str, str], kept: tuple[StackedPullRequest, ...]
    ) -> None:
        """
        Put every local branch a rebase moved back where it was, except *kept*'s.

        :param before: The commit every local branch was at before the rebase.
        :param kept: The pull requests whose branches the rebase was meant to move.
        """
        kept_references = {
            f"{Branch.namespace}/{pull_request.branch}" for pull_request in kept
        }
        for reference, commit in self._branch_heads().items():
            if reference not in kept_references and before.get(reference) != commit:
                self.git.run("update-ref", reference, before[reference])

    def _conclude_rebased(self, pull_request: StackedPullRequest) -> None:
        """
        :param pull_request: A pull request whose branch was rebased without conflict.
        """
        tip = self.git.commit_at(f"{Branch.namespace}/{pull_request.branch}")
        self.rebased_tips[pull_request.branch] = tip
        self.outcomes[pull_request.branch] = BranchRestack(
            pull_request.branch,
            pull_request.number,
            BranchRestackOutcome.RESTACKED
            if tip != self.published[pull_request.branch]
            else BranchRestackOutcome.ALREADY_CURRENT,
        )

    def _block_above(self, branch: str, blocking_branch: str) -> None:
        """
        Conclude every branch stacked on *branch* not yet concluded as blocked by
        *blocking_branch*.
        """
        for child in self.stack.children_of(branch):
            if child.branch in self.outcomes:
                continue
            self.outcomes[child.branch] = BranchRestack(
                child.branch,
                child.number,
                BranchRestackOutcome.BLOCKED_BY_BRANCH_BELOW,
                blocking_branch=blocking_branch,
            )
            self._block_above(child.branch, blocking_branch)

    # %% publishing

    def _publish(self) -> None:
        """
        Push every restacked branch in one atomic push, each leased on the commit it was
        fetched at; when the remote refuses, conclude them all refused instead.
        """
        moved = [
            restack
            for restack in self.outcomes.values()
            if restack.outcome is BranchRestackOutcome.RESTACKED
        ]
        if not moved:
            return
        push = self.git.attempt(
            "push",
            "--quiet",
            "--atomic",
            *(
                f"--force-with-lease={restack.branch}:{self.published[restack.branch]}"
                for restack in moved
            ),
            self.remote,
            *(
                f"{Branch.namespace}/{restack.branch}:{Branch.namespace}/{restack.branch}"
                for restack in moved
            ),
        )
        if push.succeeded:
            return
        for restack in moved:
            self.outcomes[restack.branch] = replace(
                restack,
                outcome=BranchRestackOutcome.PUSH_REFUSED,
                refusal=push.error_output,
            )

    def _restore_local_branches_not_published(self) -> None:
        """
        Put the local copy of every branch the restack did not publish back where it was.
        """
        for branch, restack in self.outcomes.items():
            if restack.outcome is not BranchRestackOutcome.RESTACKED:
                self.git.restore_branch(branch, self.local_before[branch])

    def _retarget_landed_bases(self) -> None:
        """
        Retarget every pull request whose base landed onto the branch it now builds on,
        once its branch builds on it.
        """
        for pull_request in self.stack.pull_requests:
            restack = self.outcomes[pull_request.branch]
            if not pull_request.landed_bases or restack.outcome.needs_attention:
                continue
            self.client.send(
                PullRequestBase(
                    repository=self.stack.repository,
                    number=pull_request.number,
                    base=Branch(self.stack.repository, pull_request.parent),
                )
            )
            self.outcomes[pull_request.branch] = replace(
                restack, retargeted_base=pull_request.parent
            )
