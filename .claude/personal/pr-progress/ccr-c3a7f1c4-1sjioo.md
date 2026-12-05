## Plan
- Opt-in krrood checkout override, documented in the README, never committed; plain uv lock
- CI: 3.12 at the lowest versions allowed, 3.13 from the lock; tests.yml budget stays 8
- No scheduled krrood-main job (owner's decision); recorded in the item's notes

## Done
- Implementation, kickoff review fixes, raised floors (incl. main's new recommender distribution)
- main merged in at 6c5db415; CI at 09a80d4f: lowest-direct failed installing Chromium (playwright 1.50 on Ubuntu 26.04); floor raised to 1.61; 495e6289's lock was resolved lowest-direct by a local sync (ruff's lock check failed), relocked 821c86f3 (all green); matrix paired to two jobs, pushed 1a694166; all checks green at 1a694166, no review comments

## Next
- Wait for review; fix what CI or reviewers raise
- Suite speed-up (hook tests' Python start-up) added as a plan item, not this PR
