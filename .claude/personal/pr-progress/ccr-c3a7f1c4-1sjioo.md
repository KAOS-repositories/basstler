## Plan
- Opt-in krrood checkout override, documented in the README, never committed; plain uv lock
- CI: suites from the lock (3.12, 3.13) and at the lowest versions allowed (3.12); tests.yml budget 9
- No scheduled krrood-main job (owner's decision); recorded in the item's notes

## Done
- Implementation, kickoff review fixes, raised floors (incl. main's new recommender distribution)
- main merged in at 6c5db415; CI at 09a80d4f: lowest-direct failed installing Chromium (playwright 1.50 on Ubuntu 26.04); floor raised to 1.61, pushed 495e6289

## Next
- Read CI at 495e6289 (lowest-direct hub browser tests at playwright 1.61, 3.13, Windows) and fix what fails
