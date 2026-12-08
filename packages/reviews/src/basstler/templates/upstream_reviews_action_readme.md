# basstler upstream reviews

Kept by basstler. Nothing here is ever merged anywhere.

- **The mirror.** Asking for a fork pull request's upstream review pushes a branch named
  `{{ refreshes }}/<pull request number>`, starting from this one, with a
  `{{ refresh }}`. That push runs `{{ mirror_workflow }}`, which reads the pull request's
  upstream review and keeps it in one comment on the fork pull request, then deletes the
  branch.
- **Requests.** Stack maintenance pushes a branch of its own under `{{ requests }}/`,
  starting from this one, with a `{{ request }}`. That push runs `{{ workflow }}`, which
  reads the upstream as the request asks and commits `{{ result }}` onto the same branch.
  Each run also deletes the request branches it made, by their `Basstler-request`
  trailer, whose last commit is over an hour old.

Install or update it with `/setup-personal-notes`, which runs
`python -m basstler.setup.steps install-upstream-reviews-action`.
