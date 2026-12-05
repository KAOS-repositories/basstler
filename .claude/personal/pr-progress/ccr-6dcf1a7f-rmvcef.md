**Plan**
- Review and merge #399 (targets `main`)

**Done**
- Copy notes and NOTICE lines removed for `code_rules/{rule,rule_module,instructions}.py`
- `CheckedFile`/`checked_file`: checkers read only their kind of file; pre-commit hook covers `pyproject.toml`
- `DownstreamRequirementChecker` and the rule; `AGENTS.md` regenerated
- Kickoff review (medium): line-location fix applied; check limited to `*.py` kept as intended
- rules and core suites pass; the basstler suite's failures come from the session environment lacking krrood-core

**Next**
- Mark #399 ready once the user has reviewed it
