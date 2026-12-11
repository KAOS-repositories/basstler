**Plan**
- Plan items record a difficulty (five levels); a model scale (`standard`, `max`) turns it into a model and effort.
- A personal setting on the notes branch picks the scale: `basstler model-scale show|set`; the plan site's picker lists every scale's choice.
- Decision of the 2026-12-11 resolve: `difficulty` is declared once for the frozen classes, in `HasDifficulty` (`ItemRecordRequest`, `PlanItemAction`). The plan's mutable `Item` cannot inherit a frozen dataclass, so it keeps its own declaration.

**Done**
- Draft pull request KAOS-repositories/basstler#418, labelled `release:minor`; `main` (94d23677) merged in 1b5e63b3, the review change is 17a23042.
- Read at 17a23042: merges into `main` without conflicts (merge probe); ruff check green; both pytest checks still running, so CI is not checked.
- Read locally: every distribution's tests pass at 1b5e63b3; plan, hub, recommender and the meta suite's plan tests pass at 17a23042.
- Review thread on `record.py` answered and resolved; thread on `structure.py` answered and left open.

**Next**
- Owner's call on the open `structure.py` thread: leave two declarations, have the action hold its `Item`, or freeze `Item`.
- Review and merge are the owner's; if review renames a level or a scale, the `difficulty` values written to the plans need another pass.
