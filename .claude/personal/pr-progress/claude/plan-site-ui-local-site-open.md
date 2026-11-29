### Plan
- Local plan site: serve on 127.0.0.1, keep last build in ~/.cache, systemd service and launcher
- Private pull request states live through the server's /github-api/ reads

### Done
- Review answered at 10e9a90f; one GraphQLListing at 4b8527d4
- e8909cc2: build status moved to the top-right corner; ServeSettings.served_by
- 817d9cf5: server reads pull requests with the gh login; pages read through it; hub 607 passes
- Live: a private pull request reads 200 through the server, 404 from GitHub without a login
- Owner's service runs from basstler-local-site-service, pinned at e8909cc2

### Next
- Read CI at e8909cc2
- Confirm the rebuilt pages on the owner's computer read through the server
- Move the pinned checkout forward when the branch changes (git -C ../basstler-local-site-service checkout --detach <commit>, then restart the service)
- Owner's call: a plan item for live CI, merge status and review threads on cards (both sites)
