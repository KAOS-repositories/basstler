### Plan
- Answer `basstler --version` without reading the playbook (about 2 s a call, four calls a session start).
- Keep the scratch layout's hook runs off the real network: read releases from the project, not GitHub.
- Give browser pages a longer wait than Playwright's 30 s default: the Windows flake on #394 was a starved runner, not a hung page.
- Measure each change on Linux and in the Windows run; open the draft PR.

### Done
- `--version` speedup with its test (2 s to 0.25 s locally).
- Found the flake's shape: both failures were each worker's first browser test, during a window where Chromium launches took 9-25 s.

### Next
- Finish the network survey of the suite, fix `runner_environment`, run the suites and pre-commit, push, open the draft PR.
