## Plan
- Resolve the 2026-12-05 review of PR 369 and its conflict with `main`.
- Merge `main`: carry its `review_comments save` step into `/pull-request-resolve` (the PR moved that text there).
- `SkillPart` becomes a frozen dataclass subclassing krrood's `Mixin` (threads: dataclass, krrood mixin).
- One word, "step", everywhere: `PartStep.stage` becomes `step`, and docstrings, messages, tests and the rule stop saying "stage".
- Drop `DocumentSuffix` for main's `FileSuffix.MARKDOWN`.
- Reply without changing code: why a step's number is the root skill's, not the step's; why the part lines are stripped from the body; how Anthropic recommends linking documents (Markdown links, not `@`).

## Done
- Merged `main` at `7e285b05`; every distribution's suite passes locally except the hub browser tests, which need a Chromium build this container lacks.

## Next
- Implement, check, `maintenance push`, update the description, reply on the threads; record the item's blocker.
