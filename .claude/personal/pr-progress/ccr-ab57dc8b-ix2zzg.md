## Plan
- Engine (basstler-recommender): tasks, task sources (startable items, pull request stages, external issues), derived leverage, ranker by kind, stage, leverage, size.
- basstler-plan: optional item `size` key naming a policy size bucket.
- basstler-github: an open pull request's changed lines and unresolved review threads; a repository's open issues with author and assignees.
- basstler-hub: the site build ranks when the registry holds a policy and writes the ranked page.
- Plan save warns of a focus the policy does not declare.
- Docs: docs/recommender.md, plan-schema.md.

## Done
- Design agreed with the owner (leverage derived; order kind, stage, leverage, size; external issue = opened by others, unassigned; size estimate on the item).
- Draft pull request #419 opened, item recorded in progress.
- Item `size` key; GitHub reads (changed lines, unresolved threads, others' issues); the engine (tasks, sources, leverage, ranker, day's queue), all with tests, pushed at 2276bf35.

## Next
- Site build runs the ranker and writes the ranked page, linked from the hub.
- Plan save warning for an undeclared focus.
- Docs, full test and lint run, pull request description, kickoff review.
