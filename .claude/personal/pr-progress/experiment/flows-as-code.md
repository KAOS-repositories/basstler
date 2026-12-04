Plan:
- A: basstler `packages/flows`: construct, syntax-tree reader, sys.monitoring tracer, call-site reasons, writer to .reviewer YAML (with `explained` per call), `basstler flows extract`
- B: business_consulting worktree branch experiment/flows-as-code: mandate flow as RunClientMandate, FlowExample, generated YAML, judged on #238 (5a2a98a vs 23f8b9d)
- C: the_reviewer local toggle: Every call (default) / Explained calls
- Findings kept in PR #396's description

Done:
- Branch experiment/flows-as-code from main 8cbb9858, worktree ../basstler-flows, draft PR #396, item recorded in progress

Next:
- Part A tests first: toy flow dataset, then construct and reader
- Ask before adding basstler-flows to business_consulting's requirements.in
