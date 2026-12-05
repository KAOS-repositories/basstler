## Plan
- Opt-in krrood checkout override, documented in the README, never committed; plain uv lock
- CI: suites from the lock (3.12, 3.13) and at the lowest versions allowed (3.12); tests.yml budget 9
- No scheduled krrood-main job (owner's decision); recorded in the item's notes

## Done
- Implementation, kickoff review fixes, raised floors (incl. main's new recommender distribution)
- main merged in at 6c5db415; pushed 09a80d4f; watching the PR

## Next
- Read CI at 09a80d4f (lint's lock check, three pytest jobs, Windows) and fix what fails
