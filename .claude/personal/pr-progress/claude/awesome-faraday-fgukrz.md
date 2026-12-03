## Plan
- PR 1 of plan `issue-work` (#366): skills extend a base skill; `/pull-request-resolve` base, `/plan-item-resolve` extends it.
- Then PR 2 (kickoff split + worktree check), PR 3 (`/work-on` router), PR 4 (issue skills), stacked.

## Done
- Skill inheritance: `Skill.base_skill`, generated Extends line, build refuses unknown steps, dropped base tools, extension of an extension; rule in AGENTS.md.
- `pull-request-resolve` + `pull-request-gathering.md`; `plan-item-resolve` reduced to its plan parts; kickoff reading set 19,993/20,000.
- Two tests read skill + base via `SkillReading` (approved by the user).
- All suites pass except hub `test_dispatch_check` private-repository test, failing identically on main.

## Next
- Draft PR, label `release:minor`, record the PR number on item `skill-inheritance`.
- Start PR 2 stacked on this branch.
