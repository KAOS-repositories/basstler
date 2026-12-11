**Plan**
- Plan items record a difficulty (five levels); a model scale (`standard`, `max`) turns it into a model and effort.
- A personal setting on the notes branch picks the scale: `basstler model-scale show|set`; the plan site's picker lists every scale's choice.
- Resolve of 2026-12-11 (KAOS-repositories/basstler#418): merge `main` (conflicts in ten files, read at 12f2b6c4 against 94d23677), then answer the two review threads asking whether `difficulty` is declared more than once.
- Decision: one `HasDifficulty` mixin declares the field for the frozen classes (`ItemRecordRequest`, `PlanItemAction`). The plan's mutable `Item` cannot inherit a frozen dataclass, so its declaration stays and its thread is answered, not resolved.

**Done**
- Draft pull request KAOS-repositories/basstler#418 opened, labelled `release:minor`.
- Read at 12f2b6c4: pytest (3.12 and 3.13) and ruff checks green; merge with `main` conflicting; one review, two unresolved threads; no upstream pull request (the project is not a fork).

**Next**
- Finish the merge, run every distribution's tests, push, reply to both threads.
- Review and merge are the owner's; if review renames a level or a scale, the `difficulty` values written to the plans need another pass.
