## Plan
- Focus areas are a `focus_areas` section of the priority policy; the recommender checks plan `focus` (`recommender check-focus`).
- basstler-recommender is the engine below basstler-hub; the hub mounts the commands; no playbook opt-in.
- Team policies are not supported yet (owner's review).

## Done
- Implemented (c0a9eb26), kickoff review fixes (9763d050), main merged in (b0e3e3d0, clean).
- Owner's review handled at f54df86a: team mentions removed, reads raise instead of returning a status, two renames; four threads resolved.

## Next
- Read CI at f54df86a.
- Four threads wait for the owner: writing projects and topics, HasRepository's meaning, a HasRemoteRoot mixin, refusing an undeclared focus at save.
- Open: whether the plan item `shared-focus-areas` stays.
