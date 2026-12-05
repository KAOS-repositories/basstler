## Plan
- Opt-in krrood checkout override, documented in the README, never committed; plain uv lock
- CI: suites from the lock (3.12, 3.13) and at the lowest versions allowed (3.12); tests.yml budget 9
- No scheduled krrood-main job (owner's decision); recorded in the item's notes

## Done
- Tests, tests.yml matrix, budget, README section; raised floors for pyyaml, markdown, nh3, pydantic, pytest
- Kickoff review: the --no-sources lock could never pass its check; owner chose the opt-in override; standing rule corrected

## Next
- Read this PR's first CI run (three pytest jobs, lint's lock check)
