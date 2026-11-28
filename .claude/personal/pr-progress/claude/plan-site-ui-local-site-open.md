### Plan
- plan-site serve on 127.0.0.1: viewer's own, collaborator and each organization's repositories with plans, plus the hub's
- Background rebuilds after the first build; install-service with a systemd unit and a desktop launcher; plan-site open
- Setup offers the local site for a private repository

### Done
- Pushed at d6c719df: listing, background rebuilds, core logger flush, launcher, setup offer, docs
- Every suite, ruff, format, skills build and code rules on added lines pass locally; live serve tested against GitHub

### Next
- Owner tests install-service on Ubuntu; CI at d6c719df not read yet
- Windows and macOS: plan-site-ui/desktop-launcher, from a Windows session
