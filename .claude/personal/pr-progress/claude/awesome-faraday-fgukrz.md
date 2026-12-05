## Plan
- Resolve the reviews of PR 369 as they come in.

## Done
- `3ad169e5` green: "step" everywhere, `SkillPart` a krrood `Mixin` dataclass, derived step numbers, "read it in full" base link.
- `d97dc2fe` (after merging `main` at `2929fa03`): `PartStep` renamed `SkillPartSection` (chosen with the user); the build refuses a part adding to no step; `docs/skills.md` skeleton. Merge probe clean.

## Next
- Read CI at `d97dc2fe` (running at push).
- Reviewer: whether a part may add to several steps (answered, left open).
- The PR was marked ready at 14:40, before the push at `d97dc2fe`: ask the user whether it goes back to draft.
- PR 371 conflicts with this branch; it needs the redesign recorded on #366.
