Plan:
- A: basstler `packages/flows` (construct, reader, tracer, call-site reasons, writer, `flows extract`)
- B: business_consulting #242: mandate flow as RunClientMandate, generated YAML, judged on #238 (5a2a98a vs 23f8b9d)
- C: the_reviewer local toggle: Every call (default) / Explained calls
- Findings kept in PR #396's description

Done:
- A built and pushed (63115fd3); ruff, code rules, flows tests pass; CI ruff fixed (a03b77ca)
- Tracer: PY_THROW/PY_UNWIND never disabled, tool freed on any exit (found by the mandate run)
- B: flow, example and flows-extract workflow on #242 (eb86272: builds the ORM first)
- C: schema `explained`, flowInView, header toggle; typecheck and 47 unit tests pass

Next:
- Extract rerun on #242: download the flows artifact, compare with the hand-written flow
- #242's only test failure is AGENTS.md vs krrood's changed rule (main will fail too): tell the user
- Judge on #238 base/head; fill Findings in #396; kickoff_review
