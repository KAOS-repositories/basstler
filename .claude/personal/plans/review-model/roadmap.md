# review-model - standing rules

- The review document is the semantic diff: every interface reads it, none re-decides it, and anyone re-derives it with the public CLI for the same commits.
- Analysis never imports the code it analyses: definitions, matches and verdicts come from source read with ast or libcst.
- Every link carries its basis - declared by the agent, derived from source, measured by a run, or proven - and only a check run outside the agent's control raises it.
- Declared, then superseded: whatever can be derived is derived, and a declaration that differs from it is a finding, never trusted.
- No false mechanical verdicts: anything unknown, unparsable or unresolved keeps its entity in review, and the false-mechanical rate is published per proof kind.
- A language model never decides a verdict, a match or a Viewed mark; its output is at most a recorded, labelled opinion.
- One catalogue of a commit's definitions, shared with the triage and plan-graph; no second reader of the same facts.
- The document is reproducible byte for byte from its key: base, head, basstler release and rule-set hash.
- The research behind this plan is the_reviewer's reports/Deterministic semantic code review.md; the team's twelve goals are its goal-by-goal section.
- Behaviour-preserving design changes are reviewed from class change facts in design-review and explained as terminological knowledge actions in knowledge-actions: https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU, sources https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/design-review.
- The semantic diff is as deterministic as the code is explicit: names reached through getattr or strings, untyped fields and isinstance branches keep entities in review, while typed, named and related code is proven. Making knowledge explicit is how more of a change becomes provable.
