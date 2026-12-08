PR #426: serve the local plan site on Windows.

Plan
- Windows counterpart of the systemd unit and desktop entry; a Windows Docker image and a workflow that install the service for real.

Done
- LogonTaskService (Task Scheduler) and StartMenuShortcut, with bases UserService and SiteLauncher; tests against a stub schtasks.
- Native Windows runner job green at 58af1b4c: task Running, site answers on its port.
- Image builds at 6a49207d; install in the container failed for the container administrator's account.

Next
- Read the image job at b45ca4b0 (runs as a real non-admin user); if the Task Scheduler cannot run a task there, limit the container check.
- Read the Windows pytest shards and Linux pytest; update the PR's "Not verified" section.
