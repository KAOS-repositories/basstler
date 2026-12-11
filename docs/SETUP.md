# First-time setup

Five steps, once per person and project. They give you personal notes that follow you
across sessions, per-pull-request progress tracking, and multi-PR plans on a live plan site.

Details of everything below: [`hooks/README.md`](https://github.com/KAOS-repositories/basstler/blob/main/plugin/hooks/README.md).

## 0. Add the plugin

basstler is a Claude Code plugin, and this repository is its marketplace.

- **Cloud sessions (claude.ai):** add it under Customize > Plugins, from the marketplace
  `KAOS-repositories/basstler` - or have an organization Owner install it for members.
  Plugins a repository names in its own settings do not load in cloud sessions.
- **Local sessions and CI:** `/plugin marketplace add KAOS-repositories/basstler`, then
  `/plugin install basstler@basstler` - or enable it for everyone working on a project in
  its committed `.claude/settings.json` (`extraKnownMarketplaces` and `enabledPlugins`).
  Locally, Claude Code updates a plugin from a marketplace you added only once you turn
  that on: in `/plugin`, open **Marketplaces**, choose basstler's and select **Enable
  auto-update**. Session start's `plugin updates` line says whether it is on, and when a
  newer release is out.

The plugin's session start installs the package at the plugin's own version into an
environment of the project's own under `~/.local/share/basstler/environments`
(`$BASSTLER_HOME/environments` when set) - nothing to install by hand.

## 1. Run the setup

In any Claude Code session on the project:

```
/setup-personal-notes
```

It creates your notes branch, records the git identity your commits are authored
with, installs what the package needs, and asks only about the decisions that
are genuinely yours. Re-running it on a set-up project changes nothing.

Colleagues can share one notes branch, and the plans on it. The repository's owner keeps
their identity at `.claude/personal/git-identity`; everyone else records theirs at
`.claude/personal/git-identities/<their GitHub login>`, so each session authors commits
as the person it works for. A colleague who may push to the repository joins its notes
branch by running the same setup once its owner has created it.

Without a session, the same setup is one command, once the package's environment exists:

```bash
"$BASSTLER_PYTHON" -m basstler.setup.personal_notes \
  --remote <your-fork-remote-or-url> --name "Your Name" --email "you@example.com"
```

`--help` lists the rest: seeding the notes from the starter template, and creating the
labels your fork lacks.

## 2. Do the steps no script can do

```bash
"$BASSTLER_PYTHON" -m basstler.setup.steps
```

The session start created that environment; see the repository's [`README.md`](https://github.com/KAOS-repositories/basstler/blob/main/README.md).

It prints these three, already filled in for your fork:

| Where | What |
| --- | --- |
| Your fork | Create the `merged`, `bug` and `in-review` labels. |
| Your Claude settings | Give Claude access to the fork on GitHub. |
| Your Claude environment | Paste the `CLAUDE_PERSONAL_NOTES_*` variables — only if you moved a setting off its default, and only for environments that clone fresh each session. |

## 3. For the stacked-PR workflow: name the project's upstream

Only if the project is a fork that uses `/stacked-pr-maintenance` or `/upstream-reviews`.
In a project that names no upstream, `/stacked-pr-maintenance` follows the clone's own
remote and promotes nothing; `/upstream-reviews` asks for the upstream the first time
it needs it, so there is nothing to do ahead of time. To name it yourself, save the repository the project's pull requests are reviewed
on to `.claude/personal/stack.toml` on your personal-notes branch, so the project commits
nothing of basstler's:

```bash
"$BASSTLER_PYTHON" -m basstler.setup.steps configure-upstream --repository <owner>/<name>
```

A project that wants every contributor to share the answer commits
`upstream_repository = "<owner>/<name>"` in `.claude/basstler/stack.toml` instead.
`check-setup.sh --require-upstream` reports whether either names one; add
`--only stack_upstream` to check that alone, so no unrelated row decides the answer.

`/upstream-reviews` reads a contributed branch's upstream pull request from one comment
on its fork pull request, which your fork's own Actions keep: its checks, the log behind
each failed check and its unresolved review threads. The workflow lives on a branch of
basstler's that shares no history with the project, so neither the project nor your
fork's default branch carries a basstler file. `/setup-personal-notes` installs it once
an upstream is named, and every session start brings it to the session's release; to do
it yourself:

```bash
"$BASSTLER_PYTHON" -m basstler.setup.steps install-upstream-reviews-action --branch-or-tag <a basstler release tag, or main>
```

That writes `basstler/upstream-reviews` on your fork: two workflows calling basstler's
reusable ones, and a README. The mirror runs whenever a branch is pushed on
`basstler/upstream-reviews-refresh/<fork pull request>`: the maintenance pass pushes one
for each branch it pushes or contributes, and `/upstream-reviews` for the pull request
it is asked about. The run reads the upstream with the fork's own token, edits the
comment and deletes its refresh branch. The other workflow answers the maintenance
pass's requests for the upstream's open pull requests, on branches under
`basstler/upstream-reviews-requests/`. The one step left to you: GitHub starts every
fork with Actions off, so enable them once at `https://github.com/<your fork>/actions`.

The fork's own token reads the upstream's checks and threads but not its job logs, so
the comment quotes each failed check from its annotations. To quote the logs instead,
store a token of yours that can read the upstream as the fork's Actions secret
`BASSTLER_UPSTREAM_READ_TOKEN`; it is optional.

A project that prefers a dispatch-only workflow on its default branch may still copy
[`examples/upstream-reviews.yml`](examples/upstream-reviews.yml) to its
`.github/workflows/upstream-reviews.yml`; that caller reads the committed
`.claude/basstler/stack.toml`. It calls this repository's reusable workflow and installs
the package, both from `main`; to pin a release instead, change both references to its
tag.

## 4. For the review triage: choose how files are marked viewed

Only if you use `basstler review-triage mark-viewed`. "Viewed" is kept for each GitHub
account, and only GitHub's GraphQL API sets it, which a Claude Code cloud session cannot
reach. There are two routes: marking from your own computer, where `gh` is logged in, or
from a repository's Actions, which `basstler review-triage set-up-mark-viewed` sets up.
[The review triage's README](review-triage/README.md) describes both and the steps for
each; in Claude Code, `/setup-review-triage` walks you through them.

## 5. For private repositories: serve the plan site on your computer

The published plan site leaves out every private repository. To see their plans, serve
the site on your own computer, as whoever `gh` is logged in as:

```bash
"$BASSTLER_PYTHON" -m basstler plan-site serve
```

It answers on `http://127.0.0.1:8765/` only, and no other computer reaches it. It shows
every repository you can read whose notes hold plans: your own, those you collaborate
on, those of each organization you belong to, and the hub's. `--repository <owner>/<name>`,
given once or more, shows only those.

It starts building as soon as it starts, and keeps the last build under
`~/.cache/basstler/plan-site`, so after a restart a page is answered from that build at
once while a new one is built. Only the very first build, which takes a few minutes, has
to be waited for. After that a page is answered from the last build at once. A view past `--stale-after-minutes` (5 by
default), or the page's Refresh button, starts a new build in the background; reload
once it is done.

To keep it running from now on and at every login, as a systemd user service, or on
Windows as a Task Scheduler task that shows no window:

```bash
"$BASSTLER_PYTHON" -m basstler plan-site install-service
```

It also adds **Basstler plans** to your desktop's apps, on Windows to the Start Menu,
which opens the site in your browser, so there is no address to remember. From a terminal,
`"$BASSTLER_PYTHON" -m basstler plan-site open` does the same. `/setup-personal-notes`
offers all of this when it sets up a private repository.

The service follows the plugin: once the plugin updates, the next session start serves
the site from the new release, keeping the service's port and repositories.

## 6. Check it worked

```bash
"${BASSTLER_PLUGIN_ROOT}/hooks/check-setup.sh"
```

Every row `ok` and you are done. Anything left says what it needs. Every session
start prints the same verdict, so you never have to remember to check.
