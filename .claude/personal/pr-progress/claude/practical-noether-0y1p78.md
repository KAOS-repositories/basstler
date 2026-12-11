Pull request #423 (draft), tracked as experiments/experiment-verdict-marks.

Plan
- Experiment and verdict marks on plans and items; `<plan-id>/*` in depends_on.

Done
- Review round 1 at 94ce952f: `PlannedWork` base of Plan and Item, a Dependency is its role;
  `Repository` from `repository_of`; `experiment:` lists questions. Both threads replied to and
  resolved; description updated. basstler, plan, hub, recommender suites pass locally.

Next
- Read CI at 94ce952f, then the owner's review.
- Once verdict-actions lands, reconcile its `decision: experiment-verdict` with `verdict: true`.
