### Plan
- Local plan site: serve on 127.0.0.1, keep last build in ~/.cache, systemd service and launcher
- Answer every review thread, owner's and code review's

### Done
- Review answered at 10e9a90f; every thread has a reply
- 4b8527d4: one GraphQLListing for the local site, upstream reviews and review triage
- hub 602, github 374, reviews 240, review-triage 108 pass locally
- Owner's service runs from basstler-local-site-service, pinned at 10e9a90f, so edits here never reach it

### Next
- Read CI at 4b8527d4
- Owner's call: fold fast private pull request states into this item (recommended) or a new item
- Move the service's pinned checkout forward when the branch changes (git -C ../basstler-local-site-service checkout --detach <commit>)
