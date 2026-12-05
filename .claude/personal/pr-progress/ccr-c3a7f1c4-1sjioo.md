## Plan
- Opt-in krrood checkout override, documented in the README, never committed; plain uv lock
- CI: suites from the lock (3.12, 3.13) and at the lowest versions allowed (3.12); tests.yml budget 9
- No scheduled krrood-main job (owner's decision); recorded in the item's notes

## Done
- Implementation, kickoff review fixes, raised floors (incl. main's new recommender distribution)
- main merged in at 6c5db415; CI at 09a80d4f: lowest-direct failed installing Chromium (playwright 1.50 on Ubuntu 26.04); floor raised to 1.61; 495e6289's lock was resolved lowest-direct by a local sync (ruff's lock check failed), relocked and pushed 821c86f3

## Next
- Read CI at 821c86f3 (lowest-direct hub browser tests at playwright 1.61, 3.13, Windows) and fix what fails
