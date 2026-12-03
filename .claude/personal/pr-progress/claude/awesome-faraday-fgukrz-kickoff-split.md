### Plan
- Split kickoff: `/pull-request-kickoff` base, `/plan-item-kickoff` extends it (plan `issue-work`, item `kickoff-split`).
- Worktree import check in `running-commands.md`.
- Keep kickoff's reading set under 20,000 characters by tightening shared documents.

### Done
- Base and extension skills, abstract `PullRequestWorkSkill` tools and `PullRequestWork` gate checks.
- Shipped plugin tested against the build's extension checks.
- Reading set at 19,825; static checks and full suites pass (hub's known main failure aside).
- Draft PR #371 on #369, `release:minor`, recorded on `kickoff-split`.

### Next
- Answer review; ask whether to rename `PlanItemSkill`.
- Then PR 3: `/work-on` and `basstler.plan.work_routing`.
