## Plan
- Policy model, registry read, `basstler recommender show-policy`, opt-in distribution
- Kickoff code review, then fixes

## Done
- RepositoryFullName wire form; NotesBranch.read_registry_file
- basstler-recommender: PriorityPolicy (_priorities.yaml), PolicyViolation, show-policy, RecommenderContribution (no entry point)
- Registered in package map, workspace and uv.lock; test_affected_tests updated (owner agreed)
- Suites pass locally except hub browser tests (Chromium mismatch in this container)

## Next
- Run the kickoff code review and push its fixes
- Owner: write their _priorities.yaml; add a PyPI pending publisher for basstler-recommender
