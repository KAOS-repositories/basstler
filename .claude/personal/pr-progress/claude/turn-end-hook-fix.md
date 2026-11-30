### Plan
- turn_end runs its own module's app under python -m, so the Stop hook finds the playbook's steps
- kickoff_review command: the session hands out its own review right after pushing; the hook only asks for one not taken

### Done
- 184c97dc: fix, module-run test, KickoffEnd.request, kickoff skill step 5; plan, rules and kickoff tests green locally
- Draft PR #351 opened

### Next
- /code-review high --fix 351 running; push its fixes
- CI on 184c97dc not read yet (local basstler/core failures came from the shared .venv's entry points)
- Then: #350's two important review findings (Stop hook crashes), and /code-review high --fix 349
