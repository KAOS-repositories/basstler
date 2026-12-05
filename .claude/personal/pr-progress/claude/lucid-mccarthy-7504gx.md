**Plan**
- Plan items record a difficulty (five levels); a model scale (`standard`, `max`) turns it into a model and effort.
- A personal setting on the notes branch picks the scale: `basstler model-scale show|set`.
- The plan site's picker lists every scale's choice and preselects the owner's.

**Done**
- Draft pull request KAOS-repositories/basstler#418 opened, labelled `release:minor`.
- Every distribution's tests, ruff, the formatter and `basstler code-rules check` pass at 12f2b6c4.

**Next**
- Review and merge are the owner's; after the release, the plan site shows each item's model and effort.
- If review renames a level or a scale, the `difficulty` values written to the plans need another pass.
