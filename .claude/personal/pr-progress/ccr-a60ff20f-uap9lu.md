PR #426: serve the local plan site on Windows.

Plan
- Windows counterpart of the systemd unit and desktop entry; a Windows Docker image and a workflow that install the service for real.

Done
- LogonTaskService (Task Scheduler) and StartMenuShortcut, with bases UserService and SiteLauncher.
- Every check green at b05f033c: native Windows install (task running, site answers), the Windows image (non-admin user registers the task), Windows and Linux pytest, ruff.
- merge-probe against main at b05f033c: CLEAN. PR description lists what was and was not verified.

Next
- Wait for the owner's review; answer its threads.
