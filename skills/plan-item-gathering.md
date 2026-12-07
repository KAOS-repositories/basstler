# A tracked plan item's context

After the stack pass. The item's record is the standing rules, `notes` and `blockers`.

## Gathering

### The brief

```bash
"${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" plan.item_brief --plan <plan-id> (--item <item-id> | --branch <branch>)
```

It prints the plan's id, title and `tracking_issue`, the item's entry and live state,
each `depends_on` entry's `is_ready`, the repository's rules (`repository_rules`,
binding every plan) and the plan's standing rules. Read nothing else of the plan:
other items are other sessions' work.

Each live-state section lists its findings, or `not_checked` with why: never call
the item clean unless `verdict` is.

- Given a pull request number, read its head branch with
  `${GITHUB_PULL_REQUEST_READ_TOOL}` (`method: "get"`), find its plan with
  `plan_id_for_branch <branch>` after `fetch_personal_notes_branch`, and pass
  `--branch`. No plan means the pull request is *untracked*: say so and skip the brief.
- An unknown plan or item fails; list what exists rather than guessing.
- Each standing rule binds the item as much as its own `notes`. `blockers` is often the
  plainest statement of what is wrong; `session` links earlier work, as context only.
- A dependency with `is_ready: false` decides what a branch can be based on: flag it
  in whatever you propose, never proceed as if it were ready.

### The tracking issue

Comments naming the item are the brief's `tracking_issue_mentions`: rerun the brief
before each push.
