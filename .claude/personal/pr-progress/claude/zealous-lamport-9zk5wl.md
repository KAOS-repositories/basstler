## Plan
- Focus areas are a `focus_areas` section of the priority policy; the recommender checks plan `focus` (`recommender check-focus`).
- basstler-recommender is the engine below basstler-hub; the hub mounts the commands; no playbook opt-in.
- Team policies are not supported yet (owner's review).

## Done
- Implemented (c0a9eb26), kickoff review fixes (9763d050), main merged in (b0e3e3d0, clean).
- Owner's review round 1 at f54df86a (CI green there); round 2 at 7bc24d53: static methods folded into `HubPriorityPolicy.from_registry`; chapter-has-a-topic recorded on `progress-meters`.

## Next
- Read CI at 7bc24d53.
- Four threads wait for the owner: renaming `registry` to `hub_registry`, HasRepository's meaning, a HasRemoteRoot mixin, refusing an undeclared focus at save.
- Open: whether the plan item `shared-focus-areas` stays.
