PR #434 (feature, stacked on #433): session start rewrites a plan site workflow an older release wrote, so sites calling basstler's former address build again without the user doing anything.

Plan:
- PlanSitePublication.refresh_site_workflow, the site_workflow_refresh command, and the session start step with its stub and tests.

Done:
- Implemented in the PR's head; focused publication, command and session start tests pass locally.

Next:
- CI; review; merge after #433 (PyPI trusted publishers first).
