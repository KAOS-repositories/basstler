## Plan
- Engine (basstler-recommender): tasks, task sources (startable items, pull request stages, external issues), derived leverage, ranker by kind, stage, leverage, size.
- basstler-plan: optional item `size` key naming a policy size bucket.
- basstler-github: an open pull request's changed lines and unresolved review threads; a repository's open issues with author and assignees.
- basstler-hub: the site build ranks when the registry holds a policy and writes the ranked page and recommendations.json.
- Plan save warns of a focus the policy does not declare.
- Docs: docs/recommender.md, plan-schema.md.

## Done
- Everything in the plan, with tests, pushed at 1c33e250 with main (aca2af2e) merged in; pull request #419 is a draft labelled release:minor, its description rewritten.
- Kickoff code review run: fixed a refused issue listing failing the build, a pull request stage offering the wrong command, and an item link built from the plan id.
- Tests read at 1c33e250: every distribution passes; the hub's 44 browser tests could not start in this container (Playwright browser build mismatch).

## Next
- Owner: review the draft and mark it ready.
- Owner decides: should an invalid policy fail the whole site build; should issues come from the project repository where notes are kept apart; should a save outside the registry fetch the registry's policy.
- Owner: add `startable-item` and `external-issue` slots to `_priorities.yaml` to see those in the day's queue.
