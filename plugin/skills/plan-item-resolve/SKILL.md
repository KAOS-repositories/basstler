---
name: plan-item-resolve
description: Resolve what stalls an underway plan item - conflicts, CI, review threads, tracking-issue discussion - on its existing branch, per the execution mode. Invoke as "/plan-item-resolve {plan-id} {item-id}" or "/plan-item-resolve {pull-request-number}". Use from a plan page's Resolve/Resume/Reconsider link or when asked to resolve, unblock or resume an item.
allowed-tools: Bash, Read, Grep, Glob, Edit, Write, AskUserQuestion, Skill, EnterPlanMode, ExitPlanMode, mcp__github__list_pull_requests, mcp__github__pull_request_read, mcp__github__get_file_contents, mcp__github__update_pull_request, mcp__claude-code-remote__subscribe_pr_activity, mcp__github__issue_read
---

# Plan item resolve

Extends [`/pull-request-resolve`](../pull-request-resolve/SKILL.md): follow it, doing what the sections below add at the steps they name.

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Plan-agnostic: never hardcode a plan id, item or branch. Resolves an item already
underway - a branch, a pull request, prior review or a recorded blocker - adding the
item's plan to what is read and recorded. Given a pull request number no plan tracks,
follow `/pull-request-resolve` alone.

## At step 1: the item's plan

Follow [`plan-item-gathering.md`](../plan-item-kickoff/plan-item-gathering.md) instead of
the base's gathering document, with this setup gate:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill plan-item-resolve; echo "setup gate exit status: $?"
```

The pull request is the item's `pull_request_number` and the branch its `branch`.
Then:

- If the item has no pull request yet (e.g. blocked before ever starting), there is no
  pull-request state to read: rely on `blockers` and `notes` and the tracking issue
  instead, and run `/upstream-reviews` only when it has a branch.
- If the plan has a `tracking_issue`, read every comment that mentions this item by
  id, branch or title: a structural change proposed there (a dependency change, a
  scope split) can be exactly why an item stalled.

## At step 3: the item's record and whether it should exist

First record what you found, per [`manifest-staleness.md`](../plan-create/manifest-staleness.md): the real blocker in
`blockers`, and `status` when it is wrong (`blocked`, `deferred`). `notes` change only when
what the item means changes. These are among the records the base's step holds to what
this run read.

Instead of asking whether the work belongs in a plan, ask whether the item should
still exist separately, by [`scope-decision.md`](../add-plan-item/scope-decision.md):
if nothing substantial would remain once the overlapping edits are removed, folding it
into that item is often the resolution — an item stuck behind its own parent is
sometimes stuck because it was never really a separate item. The same goes when two
items turn out to have built the same thing, which that document's purpose comparison
is there to catch.

Also flag:

- Any dependency that regressed or still isn't safe to build on.
- Any conflict between what `blockers` or `notes` say and what the tracking issue says.

## At step 4: the item's record

Rewrite the item's `blockers`, `notes` and `status` to say what is true now, replacing
a blocker whose recorded cause turned out to be wrong rather than adding to it; add a
roadmap entry only for a rule every later item must follow. The record's push rebuilds
the item's page on the plan site; link it with `plan_site_page_url <plan-id> <item-id>`.
