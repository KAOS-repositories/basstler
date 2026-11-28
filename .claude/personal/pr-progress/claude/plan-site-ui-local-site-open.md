### Plan
- plan-site serve on 127.0.0.1: viewer's own, collaborator and each organization's repositories with plans, plus the hub's
- Builds at start and keeps the last build in ~/.cache; background rebuilds; install-service with a systemd unit and launcher
- Setup offers the local site for a private repository

### Done
- Pushed at 0dbe9780: last build kept on disk, build at start; hub and core suites, ruff and code rules pass
- Live on Ubuntu: after a restart the first page answered in 0.005 s from the kept build

### Next
- CI at 0dbe9780 not read yet; owner review
- Windows and macOS: plan-site-ui/desktop-launcher; phones: plan-site-ui/phone-access
