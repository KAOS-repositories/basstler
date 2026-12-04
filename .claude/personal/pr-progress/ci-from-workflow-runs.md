## Plan
- Test first: refused check runs read the workflow runs; refused both reads as not reported
- `GitHubFullClient.attempt_get_pages`; `GitHubRepository.client` a `GitHubFullClient`
- `RunListing` path by commit and its combined check state
- `GitHubRepository.check_state` falls back on a 403

## Done
- Branch, draft PR #383

## Next
- Tests, then implementation
