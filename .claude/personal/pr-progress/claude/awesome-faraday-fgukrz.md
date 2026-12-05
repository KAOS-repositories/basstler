## Plan
- Resolve the 2026-12-05 review of PR 369 and its conflict with `main`.

## Done
- Merged `main` at `7e285b05` (`e5374546`); merge probe clean at `3ad169e5`.
- `88622411`: "step" everywhere, `SkillPart` a frozen dataclass on krrood's `Mixin`, `FileSuffix.MARKDOWN`. CI green.
- `3ad169e5`: `PartStep` derives its step number from `root_skill`; the generated base link says to read it in full.
- Decided with the user: skills build keeps reporting; routing stays in `/work-on`. Eight threads resolved; description updated.

## Next
- Read CI at `3ad169e5` (running at push).
- Reviewer: the part-marker thread (answered, left open).
- PR 371 conflicts with this branch; it needs the redesign recorded on #366.
