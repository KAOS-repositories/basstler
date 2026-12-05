## Plan
- Focus areas are a `focus_areas` section of the priority policy; the recommender checks plan `focus` (`recommender check-focus`).
- basstler-recommender is the engine below basstler-hub; the hub mounts the commands; no playbook opt-in.
- New item set agreed and posted on #58 (new: `shared-focus-areas`).

## Done
- Implemented (c0a9eb26), kickoff review fixes (9763d050); CI green at 9763d050.
- Plan saved, #58 commented, owner's `_priorities.yaml` declares phd, tooling, startup, side.
- PR description current, labelled `release:major`.

## Next
- Owner's review of draft PR #412.
- Open: whether a failed plans checkout should leave a repository out of `check-focus`.
