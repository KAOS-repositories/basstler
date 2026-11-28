## Plan
- Owner: PyPI pending publisher for basstler-hub-server; GHCR package public after first publish
- Review and mark ready

## Done
- basstler-hub-server: configuration (env var or `_FILE`), Starlette `/health` + signed `/webhooks`, `serve`
- Dockerfile, publish.yml `publish-image` job, `deploy-cloud-run`, README
- Restacked onto main 34f58d51; the merge probe read clean at 1ca2e719
- Plan service variables in basstler.hub_server.environment, as main's d052eb9e requires (1ca2e719)
- e1eb14ae: required `--account`, added to every gcloud command; gcloud command line classes are frozen dataclasses; docstrings use :param for every parameter and :raises
- CI at e1eb14ae: not checked yet

## Next
- Read CI at e1eb14ae
- The owner's review of #295
