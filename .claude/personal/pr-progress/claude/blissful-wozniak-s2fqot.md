## Plan
- Owner reviews PR #408 (stack engine: reader, restack, `basstler stack show|restack`)
- Later items replace v2 restack/maintenance with this engine and delete v2

## Done
- Draft PR #408: engine, commands, docs; item notes changed to "branch or PR only" (owner, 2026-12-05) and the change posted on #99
- Kickoff code review: 3 bugs fixed test-first (living branch read as landed, other stacks pulled in, listing cache mutated), test literals nit fixed; pushed 96869ace
- Suites green: stack 427, github 409, git 23, plan 406, review-triage 107, basstler 1328

## Next
- Answer review comments on #408
- Open point: DetachedCheckout leaves the checkout detached when switching back fails (pre-existing v2 behaviour), for a change of its own
