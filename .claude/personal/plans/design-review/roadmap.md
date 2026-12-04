# design-review - standing rules

- The research behind this plan: summary and recommendations https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU; its sources (the semantic code review research, the design-cleanup research, every review thread of cram2#346 and #1019) https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/design-review. Read both before starting an item.
- Flows show what a cleanup means, the class graph shows what it changed in the model, checks show what is still wrong. A design change is reviewed in all three, never in the diff alone.
- No detector or measure reaches a reviewer before the corpus experiment shows it tracks the labelled commits and threads of cram2#346 and cram2#1019.
- A measure is shown beside the views, never as a gate. A gate is an invariant someone declared (the invariants plan).
- Every detector publishes its not-useful rate and is switched off above 10% until it is reworded or fixed.
- A named design move is detected, never proven. It is proven only when replaying its knowledge actions reproduces the head (the knowledge-actions plan).
- A finding with a recipe is fixed through that recipe, never by hand; a finding without one is a decision prompt with usage evidence, never a verdict.
- Analysis never imports the analysed code: EQL queries run over the static catalogue anywhere. Anything that runs the analysed code (krrood's class diagram of imported classes, traces) runs in the reviewed repository's CI and is labelled measured.
- Every rule of review-model holds here.
- Explicit knowledge is what makes code deterministic: what the code states in types, enums, declared relations and owned methods can be queried, so tools read, prove and change it without guessing, and people review it more easily. A detector, measure or rule is worth keeping by how much it makes the code's knowledge explicit.
- The loop and criteria research behind this plan: https://claude.ai/artifact/RAaDwupvLXBY4A4fn7kqcd (summary and recommendations) and https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/agent-loops (a copy with its sources, and which item each source supports).
