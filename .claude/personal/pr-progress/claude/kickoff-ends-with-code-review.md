### Plan
- Owner review (3 inline threads on #335):
  - Skill invocations as dataclasses: core `InvocableSkill` base shared by playbook `Skill` and a new `BuiltInSkill` (Claude Code's own); `CodeReviewInvocation(effort, applies_fixes, pull_request_number)` renders `/code-review high --fix <n>`
  - Review triage runs after the code review: one core Stop hook runs contributed `TurnEndStep`s in phase order and stops at the first that keeps the turn going; kickoff review = change-the-work phase, triage = act-on-pushed-work phase
- From /code-review high: one ledger file per branch (no lost writes between worktrees); compare with the base's remote-tracking branch (stale local base)

### Done
- Draft PR #335; review fixes 0e7e3999 (untracked files, missing base, settle_due_review)
- Stack pass clean; merge probe CLEAN at 7d2b8088; CI green at 7d2b8088 (Windows skipped)
- Plan lookup for the branch *not checked*: the worktree guard refused `plan_id_for_branch` even after approval; resolved as untracked

### Next
- Implement, test, push through `maintenance push`, answer the three threads
