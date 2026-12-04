## Plan
- Add the diff hunk to `ThreadComment` (GraphQL query, REST model, recordings)
- `basstler.review_comments`: records, notes store, privacy guard, `save` and `collect` commands
- Session-start hook for `collect`; `/plan-item-resolve` reads threads through `save`
- Tests first, on recorded thread pages and a scratch notes remote

## Done
- Bootstrapped branch and draft PR #387

## Next
- Failing tests for the diff hunk and the records
