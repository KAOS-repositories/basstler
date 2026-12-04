**Plan**
- Remove the krrood copy notes from `code_rules/{rule,rule_module,instructions}.py`, and their lines from `NOTICE`
- Tests first: `DownstreamRequirementChecker` snippets (sibling pins, `[project]`, underscore spelling, `krrood-core` allowed); a repository-wide test; tests that the check gives each file only to the checkers that read its kind; the updated list of checkers
- `CodeRuleChecker` declares which kind of file it reads; `CodeRulesCheck` filters files by that kind
- New module `downstream_requirements.py`: `DownstreamDistribution`, `DownstreamRequirementChecker`
- New rule in "Package and plugin", then regenerate `AGENTS.md`; widen the pre-commit `code-rules` hook to `pyproject.toml`
- Verify: pytest for rules, core and basstler; ruff; formatter; `code-rules check`

**Done**
- Stack pass on #386 (success); branch bootstrapped on `ccr-44042f9f-6wx7sc`; draft PR #399 opened; item recorded "in progress"

**Next**
- Wait for the user to start implementation (kickoff ran in plan mode)
- Retarget #399 to `main` once #386 merges
