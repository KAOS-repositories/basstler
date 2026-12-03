# Gathering a tracked plan item's context

Follow [`pull-request-gathering.md`](../pull-request-gathering.md), adding these
after its stack pass; the item's record is the standing rules, `notes` and `blockers`.

## The brief

```bash
"${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" plan.item_brief --plan <plan-id> (--item <item-id> | --branch <branch>)
```

It prints the plan's id, title and `tracking_issue`, the item's entry, each
`depends_on` entry's live state with `is_ready`, the repository's rules
(`repository_rules`, binding every plan) and the plan's standing rules. Read
nothing else of the plan: other items are other sessions' work.

- Given a pull request number, read its head branch with
  `${GITHUB_PULL_REQUEST_READ_TOOL}` (`method: "get"`), find its plan with
  `plan_id_for_branch <branch>` after `fetch_personal_notes_branch`, and pass
  `--branch`. No plan means the pull request is *untracked*: say so and skip the brief.
- An unknown plan or item fails; list what exists rather than guessing.
- An item's `issue_number` names the issue briefing it: read it with
  `basstler.sh plan.issue_work brief <issue_number>`.
- Each standing rule binds the item as much as its own `notes`. `blockers` is often the
  plainest statement of what is wrong; `session` links earlier work, as context only.
- A dependency with `is_ready: false` decides what a branch can be based on: flag it
  in whatever you propose, never proceed as if it were ready.

## The tracking issue

If there is a `tracking_issue`, read its comments with `mcp__github__issue_read`
(`method: "get_comments"`) now and before each push: structural changes to the plan
are posted there. A failed read is mentioned, not fatal.
