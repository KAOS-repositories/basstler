Plan:
- A: basstler `packages/flows`; B: business_consulting #242, mandate flow as code, judged on #238
- Dive-deeper view: each non-trivial function once per step, with its ancestors (not built)
- Findings in PR #396's description (not written yet)

Done:
- Review of #396 answered (44fa6216); issue #410
- Study of seven flows: the view reaches every class and function, 117/126 hand-written calls
- One-step test (#242 fd7421a, renderer in the scratchpad): reasoned view 25 lines, reads as the hand-written step; its comments stay as evidence

Fixes agreed for the view, built only when the user says so:
- Trivial means only dunder, property or `return self.<attribute>`; defaults and `bool` returns show
- Detail: each kept call carries `# to …` or `# detail`; a check lists undecided ones; reader switches reasoned flow / with details
- Repeats in a step: kept when the caller differs
- A `# detail` call with reasoned calls below drops out of the reasoned view; those calls move up to its parent
- A `returns` text shows its first sentence cut near 90 chars at a clause, references as plain words; hover shows the sentence whole
- Untaken branches name the functions they would call, not their code
- A comment inside a multi-line statement covers the line below it
- Test recommendations list only branches no test of the whole suite runs
- `:return:` that only points elsewhere shows the text pointed to (a `MandateQuestion`'s question)
- `if`s of kept functions read from source, both branches; a branch no example ran is flagged and gets a test recommendation (own tab)
- A call out of src into an override shows as the src method, never traced inside; one with no src parent shows from its call site, marked outside
- Unreached functions reported as missing tests
- Toggle, hover and tab change the_reviewer, not to be changed: the user decides

Next:
- CI: #396 pytest 3.13 pending; #242 `test` failing, log not read
- With the user: Findings in #396, #238 judgement, kickoff_review
