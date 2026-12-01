## Plan
Answer the owner's review at a8c4d7f (decided with the owner, 2026-12-01):
- Drop leverage; the recommender's ItemAttribute work takes it.
- basstler-plan ships only the FocusArea base; the owner's areas go in their own playbook.
- An item names at most one focus; a plan may serve several.
- Split classification validation into one check class per rule.
- Tests: no reliance on defaults order; assert problem types.
- Focus inferred from repositories touched: new work-recommender item.

## Done
- Stack pass, merge probe CLEAN, CI green at a8c4d7f.

## Next
- Implement the above test-first, push, reply on each thread.
