# Agent loops research

When an agent loop can run unattended: review as the bottleneck, review debt in a stack, splitting experiments, and the user's criteria as the loop's verdict. It is behind the agentic-loops, invariants, design-review, experiments and recurring-concerns plans of this repository.

- [loops-review-criteria.md](loops-review-criteria.md): the research, with its sources, copied from the rendered page.

Rendered page: https://claude.ai/artifact/RAaDwupvLXBY4A4fn7kqcd.

## Where each recommendation went

| Recommendation (section 8) | Plan items |
| --- | --- |
| 1. Done means the declared criteria hold | agentic-loops roadmap; agentic-loops/stop-rule, whole-plan-loop; invariants/invariant-loop |
| 2. Competency questions first | invariants/competency-questions, safety-net-first; design-review/knowledge-accessibility |
| 3. Escape rate | agentic-loops/loop-metrics; recurring-concerns/coverage-ledger |
| 4. Recurring comments become criteria | the recurring-concerns plan; design-review/recurring-findings-to-criteria |
| 5. Constrain, don't maximise | agentic-loops/stop-rule; invariants/quality-measurements |
| 6. The review-queue limit brought forward | agentic-loops/review-queue-limit |
| 8. A declared measurement before an unattended experiment | experiments roadmap |

Recommendation 7, plans shaped for loops, is a habit of plan authoring and has no item.

## Sources by item

| Source | Section | Plan items it supports |
| --- | --- | --- |
| Little's law; Reinertsen (2009); Faros AI 2025; DORA 2025; METR's 2025 trial | 1 | agentic-loops/review-queue-limit |
| ImpossibleBench (2025); METR on reward hacking (June 2025) | 6 | agentic-loops/checker-tamper-guard; change-evidence/test-weakening |
| Grüninger and Fox (1995) | 5 | invariants/competency-questions |
| Roy and Cordy (2007), clone types | 5 | design-review/duplication-detectors |
| Chidamber and Kemerer (1994); Marcus and Poshyvanyk (C3) | 5, 6 | invariants/quality-measurements; design-review/meaning-structure-gap |
| Sadowski et al. (Tricorder, 2015) | 5 | design-review roadmap; agentic-loops/loop-metrics |
| Kalibera and Jones | 5 | change-evidence/benchmark-claims |
| Stacked changes in Gerrit (ESEM 2026); Poppendieck (2003) | 3 | recommendation 7 |
