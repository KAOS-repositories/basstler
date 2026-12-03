# design-review - standing rules

- The research behind this plan: the summary with recommendations is https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU, and its sources, kept verbatim (the semantic code review research, the design-cleanup research, every review thread of cram2#346 and cram2#1019), are https://claude.ai/artifact/YbbrzQi78oMLW7PxMfqjzn. Read both before starting an item.
- Flows show what a cleanup means, the class graph shows what it changed in the model, checks show what is still wrong. A design change is reviewed in all three, never in the diff alone.
- No detector or measure reaches a reviewer before the corpus experiment shows it tracks the labelled commits and threads of cram2#346 and cram2#1019.
- A measure is shown beside the views, never as a gate. A gate is an invariant someone declared (the invariants plan).
- Every detector publishes its not-useful rate and is switched off above 10% until it is reworded or fixed.
- A named design move is detected, never proven. It is proven only when replaying its knowledge actions reproduces the head (the knowledge-actions plan).
- A finding with a recipe is fixed through that recipe, never by hand; a finding without one is a decision prompt with usage evidence, never a verdict.
- Analysis never imports the analysed code. Anything that runs it (EQL queries, krrood's class diagram, traces) runs in the reviewed repository's CI and is labelled measured.
- Every rule of review-model holds here.
