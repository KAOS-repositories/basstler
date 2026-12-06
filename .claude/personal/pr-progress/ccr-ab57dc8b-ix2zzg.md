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

## Next
- Item `size` key, tests first.
- Engine tasks and ranker, tests first.
