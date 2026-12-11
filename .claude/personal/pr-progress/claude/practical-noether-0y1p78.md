Pull request #423 (draft), tracked as experiments/experiment-verdict-marks.

Plan
- Experiment and verdict marks on plans and items; `<plan-id>/*` in depends_on.

Done
- Review rounds 1-4 answered and resolved; last at e3a49f86: a plan's readiness leaves out
  deferred items, and a plan is deferred only when every item is and none landed.
- Merge probe CLEAN against main 302427b1 at e3a49f86; plan, hub, recommender, basstler
  suites pass locally.

Next
- Read CI at e3a49f86, then the owner's review.
- Once verdict-actions lands, reconcile its `decision: experiment-verdict` with `verdict: true`.
