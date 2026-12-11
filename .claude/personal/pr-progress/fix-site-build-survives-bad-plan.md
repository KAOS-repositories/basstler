PR #430 (bug): a malformed experiment blocks its item instead of failing the whole plan site build.

Plan:
- Read a malformed item experiment as a blocker; the site build logs it and publishes the plan.

Done:
- Fix and tests in ccd71ecc; plan, hub, recommender suites, ruff and code-rules pass locally; draft PR opened.

Next:
- CI, including the basstler suite left to it; review.
