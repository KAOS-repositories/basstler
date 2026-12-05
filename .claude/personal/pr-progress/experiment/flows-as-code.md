Plan:
- A: basstler `packages/flows`; B: business_consulting #242, mandate flow as code, judged on #238
- Dive-deeper view: each non-trivial function once per step, with its ancestors (not built)
- Findings in PR #396's description (not written yet)

Done:
- Review of #396 answered; Flow[Input, Output]; core comment model and BlockStyleYaml (44fa6216); issue #410
- Study of seven flows: the view reaches every class and function, 117/126 hand-written calls
- One-step test (#242 fd7421a, renderer in the scratchpad): reasoned view 25 lines, reads as the hand-written step

Fixes agreed for the view, built only when the user says so:
- Trivial means only dunder, property or `return self.<attribute>`; defaults and `bool` returns show
- Detail: each kept call carries `# to …` or `# detail`; a check lists undecided ones; reader switches reasoned flow / with details
- Repeats in a step: kept when the caller differs
- A `# detail` call with reasoned calls below drops out of the reasoned view; those calls move up to its parent
- A `returns` text shows its first sentence, references as plain words
- `:return:` that only points elsewhere shows the text pointed to (a `MandateQuestion`'s question)
- `if`s of kept functions read from source, both branches; a branch no example ran is flagged and gets a test recommendation (own tab)
- Fakes shown as the outside service they stand for; unreached functions reported as missing tests
- The toggle and the tab change the_reviewer, which is not to be changed: the user decides

Next:
- Ask: three fixes the test found (returns cut near 90 chars at a clause; untaken calls by function name; a comment inside a statement covers the line below); answers given in tests/ untraced; test recommendations against the whole suite
- CI: #396 pytest 3.13 pending; #242 `test` failing, log not read
- With the user: Findings in #396, #238 judgement, kickoff_review
