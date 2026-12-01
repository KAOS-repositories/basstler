PR #357 - Keep session-start tests from rewriting the suite's own environment (fixes #354)

Plan
- Guard install_package_environment against an interpreter without the full basstler distribution
- Move the session-start test, unchanged, to the basstler distribution's tests

Done
- Cause found: session start's uv sync rewrote the stack-only test environment through the stand-in
- Guard and its test, test moved, fork helper and fixture moved to test_support (fe7e6635)
- Stack, git, rules and the new basstler tests pass in their own environments

Next
- Read the full basstler suite's local result and CI on #357
