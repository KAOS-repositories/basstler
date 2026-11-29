### Plan
- PlanEdit base and one model per edit, tagged by `change`; StructuralChangeProposalPost with a YAML code-block section (YAMLCodeBlock in basstler.github.post)

### Done
- Implemented at 85d55e9f; review fixes (high) at 6b9eb266: unknown keys and two code blocks refused, JSON-mode only write, verb-phrase methods
- Shared fields moved into HasTitle, HasTrack, HasDependencies at 06c5d349; plan suite green there
- github, plan suites green locally at 6b9eb266; core and rules at 85d55e9f; ruff and code-rules check pass

### Next

- CI on 06c5d349 not read yet
- Applying edits to plan.yaml and posting from skills: feedback-intake
