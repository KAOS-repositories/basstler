## Plan
- Brief reads the item's live state: pull request, checks, unresolved threads, merge-probe conflicts, tracking-issue mentions, upstream
- Each section checked or not checked with its reason; verdict clean only when all checked and nothing to act on
- Brief held to 3 KB by bounded lists; tested

## Done
- item_live_state.py with tests; brief prints it; CheckStatus.holding_back
- plan lists basstler-stack and basstler-reviews (owner-approved)
- plan-item-gathering.md uses the brief; kickoff reading cap still held
- Kickoff code review: 3 fixed, 2 skipped (PR head branch not in records; "origin" literal)

- Merged main (3686e094): gathering doc moved to plugin/skills/, edits carried over; merge probe clean against main 1d9a9728

## Next
- Owner review; CI
