**Plan**
- Report on save the items left depending on a deferred item; mark them on the plan site

**Done**
- Report (`basstler.plan.deferred_dependencies`), printed by `basstler.plan.save_staging` after staging
- Plan site: a card blocked by a deferred dependency says so
- Merged main (88 commits): the separate `manifest_tools` subcommand is gone, since main stages the save in one Python start-up
- CI fix: `plan-schema.md` section shortened to fit the 20,000-character cap

**Next**
- Wait for CI on 152c853d and for owner review
