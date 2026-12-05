Plan:
- A: basstler `packages/flows` (construct, reader, tracer, call-site reasons, writer, `flows extract`)
- B: business_consulting #242: mandate flow as code, generated flow file, judged on #238
- Dive-deeper view: "first time in each step" (each non-trivial function once per step, with its ancestors), not built yet
- Findings kept in PR #396's description (not written yet)

Done:
- Review of #396 answered; Flow[Input, Output]; comment model and BlockStyleYaml in core (44fa6216); pyyaml approved; issue #410
- Study of seven flows: "first time in each step" reaches every class and function, 117/126 hand-written calls

Fixes agreed for the view, not built until the user says so:
- Hidden as trivial only: dunder methods, properties, and a body that is just `return self.<attribute>`; a method returning a fixed default (`return []`, `return None`, `raise UnansweredQuestion`) or a `bool` is shown
- Untraced code: show a call into a faked service as a call to the outside service it stands for; report the flow's functions the example never reached, as missing tests
- Repeats in one step: keep a repeated call when its caller differs from the earlier one; no `# to` reason required

Next:
- With the user: weak spot 2 (plumbing: can code tell it apart?)
- CI: #396 pytest 3.13 pending; #242 `test` failing, log not read yet
- With the user: Findings in #396, #238 judgement, kickoff_review
- the_reviewer: never change it
