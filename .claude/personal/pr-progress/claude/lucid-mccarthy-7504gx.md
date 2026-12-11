**Plan**
- Plan items record a difficulty (five levels); a model scale (`standard`, `max`) turns it into a model and effort.
- A personal setting on the notes branch picks the scale: `basstler model-scale show|set`; the plan site's picker lists every scale's choice.
- Decision (second review, 2026-12-11): `difficulty` is declared once, in `HasDifficulty`, a krrood `ParameterMixin` (not frozen) that `Item`, `ItemRecordRequest` and `PlanItemAction` inherit; those requests and actions are no longer frozen.

**Done**
- Draft pull request KAOS-repositories/basstler#418, labelled `release:minor`; `main` merged in 1b5e63b3; review changes 17a23042 and 4e6daf81.
- Read at 4e6daf81: merges cleanly into `main` at 302427b1 (merge probe); CI not read yet.
- Read locally at 4e6daf81: plan, hub, recommender and the meta suite's plan tests pass; ruff and the code rules check pass.
- Both review threads answered and resolved.

**Next**
- Freezing `Item` (splitting its live state out) is optional; it becomes a plan item only if the owner asks.
- Review and merge are the owner's; if review renames a level or a scale, the `difficulty` values written to the plans need another pass.
