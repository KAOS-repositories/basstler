# flows-as-code - standing rules

- A flow is plain Python: UseCase and Flow classes whose docstrings are every description the GUI shows; nobody writes flow YAML by hand.
- The skeleton is read from the syntax tree without importing; only tracing runs the code, and only in tests or CI.
- A flow's run calls only its steps and conditions; clocks, randomness and I/O come in through constructor ports that examples replace with fakes.
- A trace is deterministic: pinned PYTHONHASHSEED, injected clocks, project code only, and extracting twice gives the same files.
- Every reduction of a trace is visible: a folded loop or hidden helper always says how many calls it hides.
- The stop hook and PostToolUse hook give fast advice; the same rules re-run in CI are the verdict.
- No item after the experiment starts before its verdict, which may rewrite every one of them.
- business_consulting is the first project these flows are written in; nothing in basstler names it.
- Design cleanups are reviewed through each use case's flow at base and head, as well as through the class graph: https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU (summary and recommendations) and https://claude.ai/artifact/YbbrzQi78oMLW7PxMfqjzn (its sources, kept verbatim). golden-flows-experiment and cross-flow-consistency serve the design-review plan.
