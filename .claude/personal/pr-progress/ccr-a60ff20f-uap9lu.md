PR #426: serve the local plan site on Windows.

Plan
- Windows counterpart of the systemd unit and desktop entry; a Windows Docker image and a workflow that install the service for real.

Done
- LogonTaskService and StartMenuShortcut; every check green and merge-probe CLEAN at b05f033c.
- Review of 2026-12-09 answered at cf4424fa: ProgramCall in core (owner chose "start small here"), HasCommand/HasRelease/ServedCommand, WindowsAccount, README. 6 of 7 threads resolved. Owner chose to keep the PR ready after the push.
- Not read: the checks of cf4424fa. Upstream reviews: no upstream is named, so none exist.

Next
- Read the checks of cf4424fa and fix what fails.
- Propose the plan item moving the other subprocess call sites onto ProgramCall with /add-plan-item, then resolve thread 4853952129.
