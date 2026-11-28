## Plan
- Owner: PyPI pending publisher for basstler-hub-server; GHCR package public after first publish
- Review and mark ready

## Done
- basstler-hub-server: configuration (env var or `_FILE`), Starlette `/health` + signed `/webhooks`, `serve`
- Dockerfile, publish.yml `publish-image` job, `deploy-cloud-run`, README
- Restacked onto main 34f58d51; the merge probe read clean at 1ca2e719
- Plan service variables in basstler.hub_server.environment, as main's d052eb9e requires (1ca2e719)
- e1eb14ae: required `--account`, added to every gcloud command; docstrings use :param for every parameter and :raises
- a09f5d47: cloud_run.py docstrings explain each Google Cloud concept and why a deployment needs it
- 2dd56fcb: gcloud command line classes are plain (not frozen) dataclasses, since the recording double is mutated by tests
- CI passed at 2dd56fcb (pytest 3.12, 3.13, Windows shards 1-4, ruff, Actions usage, Windows notes setup), read 2026-11-28

## Next
- The owner's review of #295
