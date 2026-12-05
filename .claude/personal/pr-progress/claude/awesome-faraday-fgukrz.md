## Plan
- Resolve the 2026-12-05 review of PR 369 and its conflict with `main`.

## Done
- Merged `main` at `7e285b05` (`e5374546`): `review_comments save` moved into `/pull-request-resolve`. Merge probe clean at `88622411`.
- `88622411`: "step" everywhere (`PartStep.step`), `SkillPart` a frozen dataclass on krrood's `Mixin`, `DocumentSuffix` replaced by `FileSuffix.MARKDOWN`. Four threads resolved; description updated.

## Next
- User decides four open threads: raise or report in skills build; routing in `/pull-request-resolve`; derive `PartStep`'s step number; one-level-deep links to the base `SKILL.md`.
- Read CI at `88622411` (pytest was running at push).
- PR 371 conflicts with this branch; it needs the redesign recorded on #366.
