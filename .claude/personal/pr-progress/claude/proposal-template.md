### Plan
- PlanEdit base and one model per edit, tagged by `change`; StructuralChangeProposalPost with a YAML code-block section (YAMLCodeBlock in basstler.github.post)

### Done
- Implemented at 85d55e9f: edit models, proposal post, YAMLCodeBlock, SectionIsNotACodeBlock, CodeBlockLanguage.YAML
- core, github, plan, rules suites green locally at 85d55e9f; ruff and code-rules check pass

### Next
- /code-review high --fix 347, push its fixes
- CI on 85d55e9f not read yet
- Applying edits to plan.yaml and posting from skills: feedback-intake
