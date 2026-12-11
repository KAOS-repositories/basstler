Pull request #423 (draft), tracked as experiments/experiment-verdict-marks.

Plan
- Experiment and verdict marks on plans and items; `<plan-id>/*` in depends_on.

Done
- Review rounds 1-4 answered and resolved.
- Merged main (stack engine, #408) at 9b761368: import-only conflicts; merge probe CLEAN against
  091c39d8. plan, stack, github, recommender, basstler suites pass locally; hub passes but for
  its 44 browser tests, which cannot launch here (Playwright 1.65.2 wants browser build 1255).

Next
- Read CI at 9b761368, then the owner's review.
- Once verdict-actions lands, reconcile its `decision: experiment-verdict` with `verdict: true`.
