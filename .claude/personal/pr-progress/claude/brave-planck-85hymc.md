## Plan
- Owner: PyPI pending publisher for basstler-hub-server; GHCR package public after first publish
- Review and mark ready

## Done
- basstler-hub-server: configuration (env var or `_FILE`), Starlette `/health` + signed `/webhooks`, `serve`
- Dockerfile, publish.yml `publish-image` job, `deploy-cloud-run`, README
- Restacked onto main 34f58d51; the merge probe reads clean at 1ca2e719
- HubInstanceVariable, ContainerHostVariable and FILE_VARIABLE_SUFFIX moved into basstler.hub_server.environment with their tests (1ca2e719), as main's d052eb9e requires
- CI passed at 1ca2e719 (pytest 3.12 and 3.13, ruff, Actions usage, Windows setup), read 2026-11-28

## Next
- The owner's review of #295
