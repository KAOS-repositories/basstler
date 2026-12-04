# Plan site conditional reads (PR #402)

## Plan
- Builds read GitHub conditionally against the previous build's answers (ETag, 304 costs no rate limit), stored in the Actions cache.

## Done
- ResponseStore in the REST client, --response-store on the build, cache restore/save in plan-site-build.yml; tests first; live: second build 193 requests instead of 491.

## Next
- After merge and a release: check a build log's "answered as unchanged" count, which shows whether ETags hold across Actions tokens.
