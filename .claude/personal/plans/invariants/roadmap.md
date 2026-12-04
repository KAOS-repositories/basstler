# invariants - standing rules

- The research behind this plan: https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU (summary and recommendations) and https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/design-review (its sources, kept verbatim). Read both before starting an item.
- An invariant is declared, never inferred. A measurement is recorded with its unit, method and interval, keyed by commit.
- A change keeps every declared invariant or says which one it changes and why; a silent change is a regression.
- Golden outputs cover queries and rules: the result for fixed inputs, pinned in files of their own type.
- A ratchet only falls: its baseline is lowered in the commit that fixes a violation, never raised.
- A refactor states its invariants before its first change.
- Advice comes from the agent's hooks; the verdict comes from the trusted runner, as in change-evidence.
- Thresholds and bounds come from measurements, never from guesses.
- Every rule of change-evidence holds here.
- An invariant can be checked only on what the code states explicitly; a property left implicit is a claim, not an invariant.
- A competency question is declared before the code that answers it, as a failing test is.
- The loop and criteria research behind this plan: https://claude.ai/artifact/RAaDwupvLXBY4A4fn7kqcd (summary and recommendations) and https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/agent-loops (a copy with its sources, and which item each source supports).
