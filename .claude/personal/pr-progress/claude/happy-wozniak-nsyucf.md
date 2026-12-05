**Plan**
- `Dependency.is_deferred` in `basstler.plan.dependencies`
- `basstler.plan.deferred_dependencies`: the report, covering both directions (this plan's dependents, and other plans' dependents of this plan's deferred items)
- `manifest_tools deferred-dependents`, which `save-plan.sh` prints after a successful save
- Plan site: a card line naming the deferred items a dependent is blocked by

**Done**
- Bootstrapped the branch and draft pull request

**Next**
- Write the failing tests, then implement the report
