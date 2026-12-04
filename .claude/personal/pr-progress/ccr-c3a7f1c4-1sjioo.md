## Plan
- Tests first: workflow tests for the lowest-direct run, krrood-main.yml, and `uv lock --check --no-sources`
- Move the per-distribution loop to a reusable distribution-tests.yml; tests.yml calls it (3.12/3.13 locked, 3.12 lowest-direct)
- krrood-main.yml: weekly + dispatch, cram2 main beside basstler, sources honoured
- Root pyproject override to ../cognitive_robot_abstract_machine/krrood/krrood-core; dev-group lower bounds; uv lock --no-sources
- Rule text "uv lock" -> "uv lock --no-sources", regenerate AGENTS.md; CONTRIBUTING section

## Done
- Kickoff: decisions settled with the owner (committed override, --no-sources lock, base main, weekly)
- Branch bootstrapped, draft PR #401, item recorded in progress

## Next
- Implement on approval to proceed (kickoff mode is plan)
