PR #426: serve the local plan site on Windows.

Plan
- Windows counterpart of the systemd unit and desktop entry; a Windows Docker image and a workflow that install the service for real.

Done
- LogonTaskService and StartMenuShortcut; every check green at b05f033c.
- First review answered at cf4424fa: ProgramCall in core, HasCommand/HasRelease/ServedCommand, WindowsAccount, README. All 7 threads read resolved at this run.
- Second review answered at 02eea732: Account base in core, GitHubAccount (renamed), WindowsAccount subclass. Thread 4854268897 resolved; 4854291791 (prefixed-name pattern) open, owner wants a separate pull request.
- merge-probe CLEAN at cf4424fa. Not read: the checks of 02eea732 (at cf4424fa the two Windows local-site jobs, ruff and Linux 3.12 were green, the rest still running).

Next
- Read the checks of 02eea732 and fix what fails.
- Propose with /add-plan-item: the other subprocess call sites onto ProgramCall; a prefixed-name base (check krrood's pattern first). Then resolve thread 4854291791.
