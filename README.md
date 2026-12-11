# basstler

Workflow tooling for Claude Code sessions: personal notes that follow you across sessions,
per-pull-request progress, multi-PR plans on a live plan site, stacked-pull-request
maintenance and an upstream review reader.

The name is the German word for someone who builds things themselves, and shares its
first letters with the surname of the person who wrote it, Bassiouny.

basstler is maintained in the [KAOS-repositories](https://github.com/KAOS-repositories)
organization on GitHub. Setting it up: [`docs/SETUP.md`](docs/SETUP.md).
Handing a line of work to someone else: [`docs/plan-handover.md`](docs/plan-handover.md).

## What is in this repository

| Path | What it is |
| --- | --- |
| `plugin/` | The Claude Code plugin: its manifest, the skills, and the bash hooks the skills and the session start run. |
| `.claude-plugin/marketplace.json` | The marketplace that lists the plugin, so this repository is what you add it from. |
| `packages/<part>/` | One distribution each (`basstler-core`, `basstler-git`, ... and the `basstler` meta-package): its `pyproject.toml`, its part of the `basstler` namespace package under `src/`, and its tests under `tests/`. Every hook and skill runs the package as `python -m basstler.<module>`. |
| `test_support/` | The helpers, fixtures and dataset the tests of several distributions share. |
| `pyproject.toml`, `uv.lock` | The uv workspace of the distributions, its development tools, and the versions it installs at. |
| `docs/` | The setup guide and the stacked-PR workflow. |

The plugin carries no Python, and the package carries no hooks: a session start installs the
package at the plugin's own version, so the two are always one release.

## Releasing

Every push to `main` that changes anything is a release once its Tests run passes, made by
`release.yml`. A commit whose tests fail is never tagged, so installs stay on the latest
release that passed, and the next passing commit releases everything merged since. An install
takes the package from its plugin's release tag, so a change merged without one would reach
no install at all. Every change counts, not only those to the package, since a list of
shipped paths would go stale.

- **A release is only a tag on the merge commit.** No file on `main` names the version -
  the build reads it from the tag (`hatch-vcs`), and `plugin/.claude-plugin/plugin.json`
  names none - so nothing is pushed to `main` after a merge.
- **The plugin is served from the `plugin-release` branch,** which the same atomic push
  moves to the tag's `plugin/` directory alone, alongside the `release` branch it moves to
  the tag (`.claude-plugin/marketplace.json` names it as the plugin's `ref`). Its
  `plugin.json` gains the release's `version`, so claude.ai and Claude Code show which
  release a synced plugin is. A synced plugin is therefore always a release, and its
  session start installs that same release: a merge whose tests fail, or are still
  running, reaches no install at all.
- **The workflow increments the latest release's patch,** or its minor or major part when a
  pull request merged since is labelled `release:minor` or `release:major`. It then
  publishes a GitHub release with generated notes.
- **`publish.yml` publishes every distribution to PyPI** once the release run finishes: it
  builds them all from the tagged commit with `uv build --all-packages` and publishes them
  through trusted publishing, so no token is stored, each distribution from a GitHub
  environment of its own, `pypi-<distribution>`, which the run creates. It needs a
  pending trusted publisher on PyPI for each distribution's name, naming this
  repository, `publish.yml` and that environment. A release whose publishing stopped
  is finished by re-running the failed run in the Actions tab (or starting `publish.yml` there with the tag, when no run
  exists); files PyPI already holds are skipped, so nothing is uploaded twice. Each wheel
  and source distribution carries `LICENSE` and `NOTICE`. Anyone can `pip install
  basstler` without `uv`.
- **A session start installs the tag its plugin's `plugin.json` names,** and a hook
  installs again once the plugin syncs to another release. Where the two still differ, as
  after an install that failed, the session start's `release:` line and check-setup's
  `basstler_version` row say so, the row with the status `mismatched`.

## The package's own environment

**Every session start gives `basstler` an environment of its own, without asking:** one per
project, under `~/.local/share/basstler/environments` (`$BASSTLER_HOME/environments` when
`BASSTLER_HOME` is set), from an interpreter the package supports, with the package installed
into it at that project's plugin release. Worktrees of a project share its environment, and a
session runs its project's environment in every repository it has attached; the session start
exports it as `$BASSTLER_ENVIRONMENT_DIRECTORY` and its interpreter as `$BASSTLER_PYTHON`. Its
`environments:` line names any environment it removed because its project directory is gone.

Releases before per-project environments shared one at `~/.local/share/basstler/venv`. Nothing
here uses it or removes it, since a project still on an older plugin runs it: delete it once
every project has updated its plugin.

What it installs from depends on where the plugin is:

- **A plugin installed on its own** installs `basstler==<version>` from PyPI, the version
  being the release its `plugin.json` names, and uses the environment only once
  `python -m basstler --help` runs in it. When PyPI is out of reach, does not have the release
  yet (the plugin branch moves with the tag, before the files are uploaded) or the package
  does not run, it shallow-clones this repository at `<tag>` into
  `$BASSTLER_HOME/releases/<tag>` and syncs every distribution from that clone's `uv.lock`,
  not editable. A plugin naming none - a copy of the
  source tree outside a clone - installs nothing: session start says so on its
  `dependencies:` line, every hook stops with the same reason, and setup reports it as
  `mismatched`. Reinstall the plugin from the marketplace.
- **A plugin run from a clone of this repository** syncs that clone's `uv.lock` editable, so
  `import basstler` is the clone's own source.

Both create the environment and install with `uv`, the one tool that installs the workspace
from its lock and fetches a supported interpreter where none is installed. Where no `uv` is
on the path, it is installed into `$BASSTLER_HOME/uv` with the `pip` of the newest supported
interpreter - `python3.1x` on the path, then `py -3.1x` on Windows - and otherwise with the
`pip` on the path.

Three things bound it:

- **Only for someone who has already set the tooling up.** The hook stops before this
  point when it cannot reach your personal-notes branch, so a project that has never run
  `/setup-personal-notes` installs nothing at all.
- **Only what is missing or out of date.** The usual start finds the environment installed
  from the source the plugin names, looks the requirements up and runs no installer. A
  plugin update names a new source, and the environment is installed into again - also
  when the plugin is synced during a session, which a hook notices from the plugin's
  content changing since the install.
- **Never fatal.** No `pip` to install `uv` with, or no network: the summary's
  `dependencies:` line says so, naming the command to run, and the rest of the run carries
  on.

An Actions runner reaches no session hook, so a workflow that runs a module installs the
package itself - `tests/test_package_contract.py` finds every such workflow and checks that
it does.

## Running it

Every entry point is run as a module, by the package's own interpreter:

```bash
"$BASSTLER_PYTHON" -m basstler.stack configuration
"$BASSTLER_PYTHON" -m basstler.maintenance run-report --json
"$BASSTLER_PYTHON" -m basstler.plan_site --help
```

The hooks and the skills that call them all use `"${BASSTLER_PYTHON}" -m "${SOME_MODULE}"`,
with the interpreter and each module named once in
`plugin/hooks/resolve-personal-notes-config.sh`. A session finds that file through
`BASSTLER_PLUGIN_ROOT`, which the plugin's session start exports.

## Developing it

```bash
uv sync --frozen --all-packages
.venv/bin/python -m playwright install chromium
for tests in packages/*/tests; do PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest "$tests" -n auto; done
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

Each distribution's tests run in a pytest process of their own, as CI runs them, each in an
environment holding only that distribution and what its `pyproject.toml` lists.

The hook tests run `python3`, so the environment has to be first on the path, and the plan
page's script is tested in the headless Chromium Playwright installs. `ruff check`
enforces the mechanical code rules, configured in `pyproject.toml`. Python is formatted
by `python scripts/format_docstrings.py <files>` (ruff format, then docformatter where ruff
keeps its result), also run as a pre-commit hook. The rule-check and AGENTS.md hooks
run `.venv/bin/python`, so they need the environment set up above. To try a
change in a real session, start Claude Code with `--plugin-dir plugin`: the plugin then
sits in this clone, and syncs the clone editable.

### Trying it on Windows

On a Windows computer basstler needs no Docker: it installs and runs there as on Linux,
the local plan site included. The image is only a clean Windows to try a change on.

`docker/windows/Dockerfile` builds a Windows computer with Python, Git for Windows, the
GitHub CLI and this checkout installed with what its tests need. Windows containers run
only on a Windows host, with Docker switched to Windows containers:

```powershell
docker build --file docker/windows/Dockerfile --tag basstler-windows .
docker run --rm basstler-windows
docker run --rm -it basstler-windows powershell
```

The second command installs the local plan site's service and checks the Task Scheduler
task and Start Menu shortcut it leaves. No user is logged on in a container, so the task
never runs there; on a Windows desktop, `docker/windows/check-local-site.ps1` also waits
for the site to answer.

### Developing against krrood

basstler-core requires krrood-core from PyPI. For a change spanning both repositories, clone
[cognitive_robot_abstract_machine](https://github.com/cram2/cognitive_robot_abstract_machine)
next to `basstler`, add this line under `[tool.uv.sources]` in the root `pyproject.toml`,
and sync without `--frozen`:

```toml
krrood-core = { path = "../cognitive_robot_abstract_machine/krrood/krrood-core", editable = true }
```

```bash
uv sync --all-packages
```

krrood-core is then installed editable from the checkout. Never commit that line or the
`uv.lock` the sync rewrites: CI has no krrood checkout, so its `uv lock --check` and every
`uv sync --frozen` fail on them. A change needing unreleased krrood lands only once a krrood
release carries it, with the requirement's lower bound raised to that release: CI also runs
every distribution's tests at the lowest version each requirement allows.

## Licence

basstler was written by Abdelrhman Bassiouny (<bido.bassuny@gmail.com>), independently of any
employer or institution, and is maintained in the
[KAOS-repositories](https://github.com/KAOS-repositories) organization, which Abdelrhman
Bassiouny co-founded. It is licensed under
the [Apache License 2.0](LICENSE). The few modules adapted from
[krrood](https://github.com/cram2/cognitive_robot_abstract_machine/tree/main/krrood) keep
krrood's licence, the LGPL-3.0; [NOTICE](NOTICE) names them. basstler-core also
depends on krrood-core, a package of its own under that licence.

What stays in basstler, and how it relates to the paid BasstlerHub service built on it,
is in [STEWARDSHIP.md](STEWARDSHIP.md).

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
