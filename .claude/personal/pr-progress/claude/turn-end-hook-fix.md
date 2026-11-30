### Plan
- turn_end runs its own module's app under python -m, so the Stop hook finds the playbook's steps
- plan.kickoff_review hands the review out; the turn's end asks for it unless the session's transcript shows the /code-review run (owner's choice)

### Done
- 184c97dc fix + module-run test; 53aedd31 review fixes; aa26390f transcript check (SessionTranscript, HANDED_OUT stage)
- core, plan, basstler suites green locally at aa26390f; pre-commit passes; /code-review high --fix 351 done

### Next
- CI on aa26390f not read yet
