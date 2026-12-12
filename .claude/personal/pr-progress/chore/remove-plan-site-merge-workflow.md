PR #436 (chore): remove the plan site merge workflow; plan pages read PR state live and every notes push rebuilds the site, and GitHub blocked its pull_request_target trigger so it never ran. Replaces #435 (closed).

Plan:
- Stop writing it; propose removing an installed one at session start and setup.

Done:
- Removal, git removed_paths, tests in 4a88da53; plan_site tests (673), session start plan site tests, ruff, code-rules pass locally.

Next:
- CI; review; after release, users are offered the removal PR on basstler/plan-site-merge.
