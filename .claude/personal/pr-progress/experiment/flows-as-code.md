Plan:
- A: basstler `packages/flows` (construct, reader, tracer, call-site reasons, writer, `flows extract`)
- B: business_consulting #242: mandate flow as code, generated flow file, judged on #238
- Findings kept in PR #396's description (not written yet)

Done:
- Review of #396 answered: bugs, conventions and duplication fixed (d2eb423d, 83cd2d8e, 3a8957c2, 60ad5b01, f07407b0); main merged (2e461d8e)
- Flow[Input, Output]; input/output from run's :param:/:return:; trigger/tags class properties; targets and UseCase removed
- Comment model moved to core (basstler.source_comments), used by rules and flows
- #242: mandate flow on the new construct (9e1d767)
- Rule D checked on the six other flows: 29 of 78 reachable calls; no code-only rule fits every flow

Next:
- CI on f07407b0 (#396) and 9e1d767 (#242)
- Ask: core YAML helper needs pyyaml in core (new dependency)
- With the user: Findings in #396, #238 judgement, kickoff_review
- the_reviewer: never change it (restored)
