Pull request #423 (draft), tracked as experiments/experiment-verdict-marks.

Plan
- Experiment and verdict marks on plans and items; `<plan-id>/*` in depends_on.
- Review round 1: Plan and Item share `PlannedWork`, a Dependency is the role it plays;
  `repository_of`/`ItemDependency.repository` return `Repository`; `experiment:` lists questions.

Done
- Implemented at 40aaceec; main merged in at f6ffcbee.
- Review round 1 implemented locally; plan, hub, recommender suites pass.

Next
- Commit, push, reply to and resolve both threads, update the description.
- Once verdict-actions lands, reconcile its `decision: experiment-verdict` with `verdict: true`.
