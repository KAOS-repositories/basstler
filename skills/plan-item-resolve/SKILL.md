---
name: plan-item-resolve
description: Resolve what stalls an underway plan item - conflicts, CI, review threads, tracking-issue discussion - on its existing branch, per the execution mode. Invoke as "/plan-item-resolve {plan-id} {item-id}" or "/plan-item-resolve {pull-request-number}". Use from a plan page's Resolve/Resume/Reconsider link or when asked to resolve, unblock or resume an item.
allowed-tools: Bash, Read, Grep, Glob, Edit, Write, AskUserQuestion, Skill, EnterPlanMode, ExitPlanMode, mcp__github__list_pull_requests, mcp__github__pull_request_read, mcp__github__get_file_contents, mcp__github__update_pull_request, mcp__claude-code-remote__subscribe_pr_activity, mcp__github__issue_read
---

# Plan item resolve

Extends [`/pull-request-resolve`](../pull-request-resolve/SKILL.md): read it in full, then follow it, doing what the sections below add at the steps they name.

Also follow [`plan-item-gathering.md`](../plan-item-gathering.md)'s *Gathering* section at step 1.

Also follow [`plan-item-record.md`](../plan-item-record.md)'s *Planning* section at step 3.

Also follow [`plan-item-record.md`](../plan-item-record.md)'s *Carrying it out* section at step 4.

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Plan-agnostic: never hardcode a plan id, item or branch. Resolves an item already
underway - a branch, a pull request, prior review or a recorded blocker - adding the
item's plan to what is read and recorded. Given a pull request number no plan tracks,
follow `/pull-request-resolve` alone.

## At step 1: the item's gate and state

Also run this skill's own gate, which checks what saving the plan needs:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill plan-item-resolve; echo "setup gate exit status: $?"
```

The pull request is the item's `pull_request_number` and the branch its `branch`. An
item with neither has no pull-request state to read: rely on its record and the
tracking issue. In the tracking issue, read every comment that names this item by id,
branch or title - a dependency change or a scope split proposed there can be why it
stalled.
