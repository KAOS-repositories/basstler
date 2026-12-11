PR #429 (bug): plan site logon task ends its whole process tree before reinstalling, and reports its command's exit code.

Plan:
- End the task through a shipped PowerShell script (taskkill /T); refuse update-service when another server holds the port; run the command through pythonw + hidden_console (CREATE_NO_WINDOW) instead of conhost --headless.

Done:
- Both fixes with tests, live-checked on Windows 11 (aa0f1c6c); hub suite, ruff, code-rules pass locally. Windows image CI failure was a Docker Hub timeout, re-run.

Next:
- CI on aa0f1c6c (stub tests run only on Linux); review.
