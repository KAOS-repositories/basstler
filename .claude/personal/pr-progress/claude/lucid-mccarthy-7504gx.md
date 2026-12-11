**Plan**
- Plan items record a difficulty (five levels); a model scale (`standard`, `max`) turns it into a model and effort.
- A personal setting on the notes branch picks the scale: `basstler model-scale show|set`; the plan site's picker lists every scale's choice.
- Decision (2026-12-11): keep the requests and card actions frozen (01ace140 reverts the unfreezing). `difficulty` stays declared on `Item` and in `HasDifficulty` until `core-robustness/frozen-item` splits `Item`'s live state out and freezes it.
- Two code rules added from the review (8c98b765): a *Mutability* section and "change the class that does not fit".

**Done**
- Draft pull request KAOS-repositories/basstler#418, labelled `release:minor`; `main` merged in ae2229c5.
- Read at 8c98b765: merges cleanly into `main` at 302427b1 (merge probe). CI not read at this commit.
- Read locally: plan, hub and recommender suites pass at ae2229c5; the rules' tests and ruff pass at 8c98b765.
- Thread on `record.py` resolved; thread on `structure.py` answered and reopened, waiting on `frozen-item`.
- Plan item `core-robustness/frozen-item` recorded (difficulty `design`).

**Next**
- Review and merge are the owner's. `frozen-item` starts after #418 merges.
- If review renames a level or a scale, the `difficulty` values written to the plans need another pass.
