## Plan
- Focus areas become a `focus_areas` section of the priority policy; the recommender checks plan `focus` against it.
- Remove `FocusArea` (playbook component) and `ValidationConfiguration.focus_areas`; basstler-plan keeps shape checks only.
- basstler-recommender becomes the engine below basstler-hub; remove `RecommenderContribution`'s opt-in; hub mounts the commands.
- Rewrite `docs/recommender.md`; agree the new item set with the owner and post it on #58.

## Done
- Draft PR #412 opened, item recorded in progress.

## Next
- Tests first for `focus_areas` in the policy.
