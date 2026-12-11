Pull request #423 (draft), tracked as experiments/experiment-verdict-marks.

Plan
- Experiment and verdict marks on plans and items; `<plan-id>/*` in depends_on.

Done
- Review rounds 1-3 answered and resolved; last at 5c4c2aab: MalformedExperiment subclasses
  picked by krrood's SpecificityRule, `from_experiment`.
- Merged main (deferred dependencies) at 4007b0ef; merge probe CLEAN against 302427b1.
  plan, hub, recommender, basstler suites pass locally at 5c4c2aab.

Next
- Read CI at 5c4c2aab, then the owner's review.
- Once verdict-actions lands, reconcile its `decision: experiment-verdict` with `verdict: true`.
