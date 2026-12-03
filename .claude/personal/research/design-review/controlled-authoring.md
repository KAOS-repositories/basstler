# Controlled authoring: agents write the code forms our analyses assume

When a problem is too hard to solve in general, control the problem. Python lets the same knowledge be written in many implicit ways (`getattr`, names in strings, `isinstance` branches, untyped fields), and every proof, detector, recipe, diff and query has to handle them all. If agents write in a narrower, explicit profile, each analysis only handles the forms the profile allows. This is the explicit-knowledge thesis applied to how code is written: Black's normalisation makes AST-equality proofs possible, Temporal's workflow restrictions make replay deterministic, and flows-as-code's restricted `run` makes a flow's skeleton readable without running it.

## Where constraints hurt models, and where they help

- Format restrictions imposed while a model generates lower its reasoning, the stricter the more ([Tam et al., EMNLP 2024](https://arxiv.org/abs/2408.02442)).
- When an analyzer's alert contradicts the task, models tend to follow the analyzer and break the program ([arXiv 2611.26312](https://arxiv.org/pdf/2611.26312)).
- Repository instruction files did not raise task success, and LLM-written ones lowered it (Gloaguen et al., cited in deterministic-semantic-code-review.md).
- Type-constrained decoding more than halved compilation errors and raised functional correctness ([Mündler et al., PLDI 2025](https://arxiv.org/abs/2504.09246)).
- Static-analysis feedback in a loop improves code quality, most clearly where fixes are local ([arXiv 2508.14419](https://arxiv.org/abs/2508.14419v1), [arXiv 2412.14841](https://arxiv.org/abs/2412.14841)).

## How to control the problem without hindering the agent

1. Constrain the result, not the thinking: the agent reasons and drafts freely; the profile is checked on the edit, in the stop hook and in CI.
2. Make the constrained form the shortest to write: scaffolds and recipes generate it.
3. Every rule carries its fix where one exists; mechanical fixes apply themselves.
4. Give a rule when it fires, on the lines just edited, instead of a growing instruction file.
5. Apply the profile to new and changed code; hold old code with ratchets.
6. A rule that conflicts with the task is a question or a declared waiver, never a workaround.
7. A rule stays only if measurement shows it raises determinism without lowering task success.

The plan carrying this out is `authoring-profile` in KAOS-repositories/basstler.
