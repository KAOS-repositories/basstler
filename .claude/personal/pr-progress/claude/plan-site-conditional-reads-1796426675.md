# Plan site conditional reads (PR #402, actions-budget/plan-site-conditional-reads)

## Plan
- Builds read GitHub conditionally against the previous build's answers (ETag, 304 costs no rate limit), stored in the Actions cache.

## Done
- ResponseStore in the REST client; the build's own client holds it (--response-store); cache restore/save in plan-site-build.yml; live: second build 193 requests instead of 491.
- CI fix 81255977: from_environment back as on main; plan/github/hub suites pass locally.

## Next
- CI on 81255977.
- After merge and a release: a build log's "answered as unchanged" count shows whether ETags hold across Actions tokens.
