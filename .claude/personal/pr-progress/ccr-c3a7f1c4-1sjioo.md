## Plan
- Override krrood-core to a checkout beside basstler; lock with uv lock --no-sources
- CI: lint checks the lock without sources; suites run from the lock (3.12, 3.13) and at the lowest versions allowed (3.12)
- No scheduled krrood-main job (owner's decision); recorded in the item's notes

## Done
- Tests (test_dependency_resolution.py), override, lock, tests.yml matrix, budget 9, rule text + AGENTS.md, README section
- Lowest-version run reproduced locally: raised pyyaml, markdown, nh3, pydantic, pytest floors; all suites pass but hub's browser tests (no browser download here)

## Next
- Kickoff review, then read this PR's first CI run (three pytest jobs)
