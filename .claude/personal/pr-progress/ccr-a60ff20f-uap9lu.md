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
- Not read: the checks of ace2b9c2.

Next
- Read the checks of ace2b9c2 and fix what fails.
- Propose with /add-plan-item: a code rule with a fix for a started Python interpreter lacking -X utf8 (owner asked; fixers are on main, about 15 call sites); the other subprocess call sites onto ProgramCall; a prefixed-name base (check krrood's pattern first). Then resolve thread 4854291791.
