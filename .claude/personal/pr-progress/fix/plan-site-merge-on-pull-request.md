PR #435 (bug): the plan site merge workflow runs on pull_request, since GitHub blocks pull_request_target on public repositories and every run failed to start.

Plan:
- Switch the template and this repository's copy to pull_request; skip a fork's pull request.

Done:
- Fix and tests in 8455e6e3; 19 merge workflow tests pass locally; the PR's own open event ran the workflow and started a site build.

Next:
- CI; review; merge (session start then proposes it to every notes repository).
