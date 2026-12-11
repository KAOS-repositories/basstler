PR #429 (bug): end the plan site's Task Scheduler task with its whole process tree before reinstalling it.

Plan:
- End the logon task through a shipped PowerShell script that taskkills each instance's tree; refuse update-service when another server holds the port.

Done:
- Reproduced (schtasks /End kills only conhost; conhost --headless reports 0); fix, tests, hub suite, ruff, code-rules pass locally; draft PR opened.

Next:
- Wait for CI (stub tests run only on Linux) and review on #429.
