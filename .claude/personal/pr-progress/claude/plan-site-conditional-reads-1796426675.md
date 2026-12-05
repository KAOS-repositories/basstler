# Plan site conditional reads (PR #402, actions-budget/plan-site-conditional-reads)

## Plan
- Builds read GitHub conditionally against the previous build's answers (ETag, 304 costs no rate limit), stored in the Actions cache.

## Done
- ResponseStore in the REST client; the build's own client holds it (--response-store); cache restore/save in plan-site-build.yml; live: second build 193 requests instead of 491.
- CI green at 81255977. Review answered at e39d61d1: HasEntityTag mixin, ResponseStore a ValidatedJSONModel, ResponseHeader in the stand-in; main merged, merge probe CLEAN.
- JSON-file base and rule split off as code-rule-fixes/json-file-model (#389).

## Next
- CI on e39d61d1 (not read yet).
- Open thread: body typed dict | list, not dict (listing pages are arrays); left for the reviewer.
- After merge and a release: a build log's "answered as unchanged" count shows whether ETags hold across Actions tokens.
