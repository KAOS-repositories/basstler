## Plan
- `basstler info <plan> <item>` (or `--branch`): summary from the item's `problem`, then the problem, its place in the plan and computed importance (what waits on it, longest chain through it).
- New item field `problem`, required on new items through `NewItemRequirement`, capped at 600 characters; `item_bootstrap record/update --problem <file>`.

## Done
- Implemented, documented and tested; committed as fcf57a00.
- plan suite green (413), basstler plan/bootstrap suite green (227) at fcf57a00; handover datasets and four bootstrap tests given a problem (user approved the test edits).
- ruff, docformatter, code-rules check pass.

## Next
- Draft PR #409 waits on the user's review.
