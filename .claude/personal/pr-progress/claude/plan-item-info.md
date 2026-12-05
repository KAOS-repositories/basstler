## Plan
- `basstler info <plan> <item>` (or `--branch`): summary from the item's `problem`, then the problem, its place in the plan and computed importance (what waits on it, longest chain through it).
- New item field `problem`, required on new items through `NewItemRequirement`, capped at 600 characters; `item_bootstrap record/update --problem <file>`.

## Done
- Implemented, documented and tested; committed as fcf57a00.
- plan suite green (413); handover datasets and four bootstrap tests given a problem (user approved the test edits).
- ruff, docformatter, code-rules check pass.

## Next
- Confirm the bootstrap suite rerun is green, merge main (48 commits ahead), retest.
- Push, open the draft pull request labelled `release:minor`.
