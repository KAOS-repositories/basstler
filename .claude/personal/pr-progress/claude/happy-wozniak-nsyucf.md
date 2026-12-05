**Plan**
- Report on save the items left depending on a deferred item; mark them on the plan site

**Done**
- `Dependency.is_deferred`; `DependencyReference.qualified_in` / `written_in`
- `basstler.plan.deferred_dependencies` report: the plan's own dependents and other plans' dependents of its deferred items
- `manifest_tools deferred-dependents`, printed by `save-plan.sh` after a successful save; failure of the report never fails the save
- Plan site: a card blocked by a deferred dependency says so (not shown on done items)
- `plan-schema.md` section "Depending on a deferred item"
- Kickoff review (medium): 2 fixes applied; skipped the per-deferred-item directory rescan (deferred items are few)

**Next**
- Owner review of the draft
