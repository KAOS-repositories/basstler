### Plan
- PlanEdit base and one model per edit (added, removed, moved, re-scoped, dependencies rewired), tagged by `change`
- StructuralChangeProposalPost: "What changes and why" + "Plan edits" (YAML list in a code block), reading back from a comment
- Tests first in packages/plan/tests/plan/test_structural_change.py

### Done
- Bootstrapped: branch claude/proposal-template, draft PR #347, item recorded in progress

### Next
- Write failing tests, then the edit models and post
