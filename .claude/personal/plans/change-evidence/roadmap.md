# change-evidence - standing rules

- No record, no badge: a claim shows as verified only when an evidence record for the same head commit backs it; otherwise it shows as claimed, unproven.
- The coding agent never writes a claim: test markers say why a test exists, and claims are derived from markers and base and head outcomes.
- Regressions are shown whether anyone claimed them or not.
- Evidence runs only on the reviewed repository's own CI and is signed there; BasstlerHub verifies records and never runs a pull request's code.
- A head test failing on the base counts as a fixed bug only when it fails on an assertion; a missing name or import is new behaviour.
- A strength qualifier never upgrades a claim: a claim resting on a weak test shows as weak.
- A speed claim names the function or flow measured, the measurement model and a confidence interval; no interval, no claim.
- Selection for evidence is coverage-based and safe; a learned or sampled selection never backs an unchanged claim.
- Thresholds, repeat counts and budgets come from measurements on business_consulting, never from guesses.
- Declared invariants (golden outputs of queries and rules, ratchets, speed bounds, quality measurements) build on this plan's runs and records in the invariants plan: https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU (summary and recommendations) and https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/design-review (its sources, kept verbatim).
