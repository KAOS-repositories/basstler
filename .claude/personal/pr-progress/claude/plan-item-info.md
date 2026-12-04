## Plan
- `basstler info <plan> <item>` (or `--branch`): summary from the item's `problem`, then the problem, its place in the plan and computed importance (what waits on it, longest chain through it).
- New item field `problem`, required on new items through `NewItemRequirement`, capped at 600 characters; `item_bootstrap record/update --problem <file>`.

## Done
- Field, size limit, requirement, `DependencyGraph` dependents/chain queries, shared `CheckedOutPlan` loader, `info` command, docs and example, tests.
- ruff, docformatter and code-rules check pass; ran against a real plan.

## Next
- Confirm the full plan/bootstrap/hub suites pass; settle any existing test that adds a new item without a `problem`.
- Commit, push, open the draft pull request labelled `release:minor`.
