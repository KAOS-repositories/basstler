# authoring-profile - standing rules

- The research behind this plan: https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/design-review (controlled-authoring.md first), and the summary https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU.
- If a problem is too hard to solve in general, control the problem: agents write the code forms our analyses assume, so proofs, detectors, recipes, diffs and queries face a narrower problem.
- Constrain the result, never the thinking: the agent reasons and drafts freely, and the profile is checked on the edit, in the stop hook and in CI, never imposed while the model generates.
- Every profile rule names the analyses it enables; a rule no analysis needs is not in the profile.
- The explicit form is the shortest one to write: scaffolds generate it and mechanical fixes apply themselves.
- The profile applies to new and changed code; old code is held by ratchets.
- A rule that conflicts with the task is a question to the user or a declared waiver with its reason, never a workaround.
- A rule stays only if measurement shows it raises determinism without lowering task success.
