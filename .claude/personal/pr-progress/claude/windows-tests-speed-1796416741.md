### Plan
- Draft PR KAOS-repositories/basstler#395: `--version` skips the playbook, scratch runs read releases from the project, browser pages refuse unrouted web requests and wait up to 90 s.

### Done
- All three changes, each with a test that failed first. Every distribution's suite passes locally at b5824d8d.
- Setup tests about a third faster locally (37.4 s to 25.2 s for the slowest). Their real-network calls went from 72 to 0.
- Pushed b5824d8d and opened #395 as a draft. Its CI is not read yet.

### Next
- Once it is out of draft, read the Windows run's timings and add them to the description.
- Left for later: default_branch_sync `--help` runs the real sync; group test_distribution_build's tests onto one worker.
