## Plan
- Engine (basstler-recommender): tasks, task sources (startable items, pull request stages, external issues), derived leverage, ranker by kind, stage, leverage, size.
- basstler-plan: optional item `size` key naming a policy size bucket.
- basstler-github: an open pull request's changed lines and unresolved review threads; a repository's open issues with author and assignees.
- basstler-hub: the site build ranks when the registry holds a policy and writes the ranked page and recommendations.json.
- Plan save warns of a focus the policy does not declare.
- Docs: docs/recommender.md, plan-schema.md.

## Done
- Design agreed with the owner (leverage derived; order kind, stage, leverage, size; external issue = opened by others, unassigned; size estimate on the item).
- Item `size` key, GitHub reads, the engine, the site's ranked page and JSON file, the hub link, the save warning (`basstler recommender check-plan-focus`), the docs: committed through 9bf61938, each with tests.
- Decided while building: the save warning reads the policy on the notes branch it saves to (the registry's own saves); a save elsewhere does not fetch the registry. Flagged in the pull request description for the owner.

## Next
- Read the full test run, push, rewrite the pull request description.
- Run the kickoff review and the code review it prints; push its fixes.
- Owner: add `startable-item` and `external-issue` slots to `_priorities.yaml` to see those in the day's queue; decide whether a save outside the registry should fetch the registry's policy.
