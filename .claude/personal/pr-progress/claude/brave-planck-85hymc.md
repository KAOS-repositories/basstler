## Plan
- Read CI at 1ca2e719 and fix whatever it reports
- Owner: PyPI pending publisher for basstler-hub-server; GHCR package public after first publish

## Done
- basstler-hub-server: configuration (env var or `_FILE`), Starlette `/health` + signed `/webhooks`, `serve`
- Dockerfile, publish.yml `publish-image` job, `deploy-cloud-run`, README
- Restacked onto main 34f58d51; the merge probe reads clean at 1ca2e719
- HubInstanceVariable, ContainerHostVariable and FILE_VARIABLE_SUFFIX moved into basstler.hub_server.environment with their tests (1ca2e719), as main's d052eb9e requires
- Locally at 1ca2e719: hub-server and core suites, ruff, code-rules check, uv lock --check pass; other suites left to CI

## Next
- CI result at 1ca2e719 (running)
