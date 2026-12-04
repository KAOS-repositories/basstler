## Plan
- Follow-up to #386: depend on krrood-core 26.11 in basstler-core, replace the krrood copies it ships, update the copy-never-import rule, and measure the cost in install size and start-up time.

## Done
- krrood-core added to basstler-core and locked (uncommitted). Baseline measured: CLI --help 1.14 s median, site-packages 276604 kB; krrood-core wheel 98.6 kB, sortedcontainers 29.6 kB, rustworkx already a dependency.
- Found krrood's classproperty (release 26.11.0 and main b48f5d6) lets a subclass skip an abstract classproperty; basstler's copy refuses it.

## Next
- Owner decides classproperty: keep basstler's copy until krrood releases a fix (recommended), or switch anyway.
- Then swap DataclassException and Mixin, run every suite, measure again, open the PR stacked on #386.
