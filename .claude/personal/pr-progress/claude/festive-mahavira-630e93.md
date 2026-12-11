PR #429 (bug): plan site logon task ends its whole process tree before reinstalling, waits for the Scheduler to see it ended, and reports its command's exit code.

Plan:
- End the task through a shipped PowerShell script (taskkill /T, then wait until no instance runs); refuse update-service when another server holds the port; run the command through pythonw + hidden_console (CREATE_NO_WINDOW, argparse) instead of conhost --headless.

Done:
- All of it pushed; live-checked on Windows 11 (exit code 3 reported, reinstall while running starts a fresh instance). Package-contract tests pass locally; hub suite not rerun locally on the last commit (user asked to rely on CI).

Next:
- CI on the latest commit; review.
