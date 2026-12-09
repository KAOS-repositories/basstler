PR #426: serve the local plan site on Windows.

Plan
- Windows counterpart of the systemd unit and desktop entry; a Windows Docker image and a workflow that install the service for real.

Done
- LogonTaskService and StartMenuShortcut; every check green at b05f033c.
- First review answered at cf4424fa: ProgramCall in core, HasCommand/HasRelease/ServedCommand, WindowsAccount, README. All 7 threads read resolved at this run.
- Second review answered at 02eea732: Account base in core, GitHubAccount (renamed), WindowsAccount subclass. Thread 4854268897 resolved; 4854291791 (prefixed-name pattern) open, owner wants a separate pull request.
- merge-probe CLEAN at cf4424fa.
- 4d70f2aa: the program call test starts its interpreter with -X utf8 (owner approved changing the test), after Windows shard 4 failed at cf4424fa.
- ace2b9c2: the image job starts Docker's service first; at 4d70f2aa it failed with no Docker daemon, a runner fault (same files passed at 02eea732).
- All 9 review threads read resolved at ace2b9c2; 4854291791 answered with the item prefixed-name-base.
- Follow-up items recorded (not started): code-rule-fixes/interpreter-utf8-fix, bash-to-python/program-calls, krrood-basstler-codevelopment/prefixed-name-base. The first two start after #426 merges.
- Checks at ace2b9c2: ruff, docs, Actions usage and the Windows desktop job green; the image job, the four Windows shards and both Linux pytest jobs still running.

Next
- Read the remaining checks of ace2b9c2 and fix what fails.
