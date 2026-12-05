**Plan**
- Review and merge #399 (targets `main`)

**Done**
- Copy notes and NOTICE lines removed for `code_rules/{rule,rule_module,instructions}.py`
- `CheckedFile`/`checked_file`: checkers read only their kind of file; pre-commit hook covers `pyproject.toml`
- `DownstreamRequirementChecker` and the rule; `AGENTS.md` regenerated
- Kickoff review (medium): line-location fix applied; check limited to `*.py` kept as intended
- Resolve: merged `main` (7110fc1) at 61c7ef1; the conflict in `test_support/basstler_testing/constants/paths.py` kept both appended classes (`DownstreamRequirementSnippet`, main's `PriorityPolicyFile`). Merge probe clean at 61c7ef1
- At 61c7ef1: ruff, ruff format, `code-rules check` and every package suite pass (basstler 1321 passed). hub: 586 passed, 44 browser tests errored: Playwright's Chromium is missing from the session container
- The user confirmed the item is finished; #399 stays ready for review

**Next**
- Review and merge #399
