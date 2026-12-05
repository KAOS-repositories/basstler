## Plan
- Move DetachedCheckout/RestackWorktree into basstler.git.worktree
- Repository paths: open PRs onto a branch, closed PRs from a branch
- basstler.pull_request_stack: stack read from PR bases (landed links via merged PRs), tests on a recorded client
- Restack: rebase --update-refs per chain in a worktree, per-branch conflicts, atomic push with leases, retarget landed bases; tests on ForkCheckout
- `basstler stack show|restack` (branch or --pull-request), contribution CommandGroup
- ruff, format hook, suite; push; kickoff review

## Done
- Draft PR #408 opened, item recorded in progress
- Item notes: branch or PR only (owner, 2026-12-05); posted on #99

## Next
- Write the reader's tests first
