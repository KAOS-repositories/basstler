## Plan
- Merge origin/main into the experiment tree and wire it through the playbook (commands, skills, turn-end step, PostToolUse hook, ItemChecks, locations)
- Experiment tests pass on the merged tree

## Done
- Merge, wiring and skills build (1db679de); review fixes (e4418b16, 6af2a148); per-distribution CI fix (74c7da04)
- Suites green: core, plan, github, hub, git, build, packaging, notes, review-triage, reviews, rules, stack, and the basstler plan/skills/session-start/save-plan tests

## Next
- CI on #382 for the rest of the basstler package's tests
- Owner: decide whether owner steps are exempt from the new-item `kind` requirement
- Later items carve this tree into the parts; #235 stays open
