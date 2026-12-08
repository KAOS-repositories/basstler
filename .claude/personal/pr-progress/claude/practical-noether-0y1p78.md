Pull request #423 (draft), tracked as experiments/experiment-verdict-marks.

Plan
- Experiment and verdict marks on plans and items; `<plan-id>/*` in depends_on.

Done
- Implemented at 40aaceec: model, references, validation, cycle graph, plan site, recommender,
  handover, docs (experiments.md). Every package's suite passed locally at 40aaceec; CI not read.

Next
- Read CI on #423, then review.
- Once verdict-actions lands, reconcile its `decision: experiment-verdict` with `verdict: true`.
