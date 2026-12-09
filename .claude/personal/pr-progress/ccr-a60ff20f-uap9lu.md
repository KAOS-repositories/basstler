PR #426: serve the local plan site on Windows.

Plan (resolve of the owner's review of 2026-12-09, 7 threads, read at b05f033c; checks green and merge-probe CLEAN there)
- Repeated command/release fields (logon_task.py 84, 89; user_service.py 38): HasCommand and HasRelease mixins, and ServedCommand inheriting both, shared by UserService and InstalledLogonTask.
- Command type (user_service.py 127, 318): owner chose "start small here": ProgramCall in basstler-core, used by UserService.command, the systemctl/schtasks calls and starting_steps (tuple[ProgramCall, ...]). The other subprocess call sites go to a plan item proposed with /add-plan-item, not built here.
- Account type (logon_task.py 110): a WindowsAccount dataclass instead of str.
- README question: no Docker is needed on a real Windows machine; say so in the README.

Done
- LogonTaskService and StartMenuShortcut; every check green at b05f033c.

Next
- Implement the plan with tests, push with maintenance push, answer and resolve the threads, update the description.
