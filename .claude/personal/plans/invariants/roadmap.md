# invariants - standing rules

- The research behind this plan: https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU (summary and recommendations) and https://claude.ai/artifact/YbbrzQi78oMLW7PxMfqjzn (its sources, kept verbatim). Read both before starting an item.
- An invariant is declared, never inferred. A measurement is recorded with its unit, method and interval, keyed by commit.
- A change keeps every declared invariant or says which one it changes and why; a silent change is a regression.
- Golden outputs cover queries and rules: the result for fixed inputs, pinned in files of their own type.
- A ratchet only falls: its baseline is lowered in the commit that fixes a violation, never raised.
- A refactor states its invariants before its first change.
- Advice comes from the agent's hooks; the verdict comes from the trusted runner, as in change-evidence.
- Thresholds and bounds come from measurements, never from guesses.
- Every rule of change-evidence holds here.
