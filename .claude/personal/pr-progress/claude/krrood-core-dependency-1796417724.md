## Plan
- Depend on krrood-core 26.11 in basstler-core and import what it ships instead of copying it; keep the copies no release ships in a usable form. Stacked on #386.

## Done
- PR #397 (draft, release:minor) at cba0f77: DataclassException and Mixin from krrood-core; classproperty kept (krrood's loses abstractness, new test); rule, AGENTS.md, NOTICE, README updated; cost measured (614 kB, +11 ms import, CLI unchanged). All suites green.
- krrood classproperty fix drafted as a patch (commit 94a6d160 in a local krrood clone), for the owner to open on krrood.

## Next
- Owner opens the krrood fix; once a krrood release carries it, switch basstler.class_property to krrood's and drop the copy.
- Retarget #397 to main once #386 merges.
