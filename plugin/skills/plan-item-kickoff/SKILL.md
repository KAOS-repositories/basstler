---
name: plan-item-kickoff
description: Start one tracked plan item: gather its context, open its branch and draft PR, record it, then plan or implement per the execution mode. Invoke as "/plan-item-kickoff {plan-id} {item-id}". Use from a plan page's "Start now" link or when asked to start or kick off an item.
allowed-tools: Bash, Read, Grep, Glob, Edit, Write, AskUserQuestion, Skill, EnterPlanMode, ExitPlanMode, mcp__github__list_pull_requests, mcp__github__pull_request_read, mcp__github__get_file_contents, mcp__github__update_pull_request, mcp__claude-code-remote__subscribe_pr_activity, mcp__github__create_pull_request, mcp__github__issue_read
---

# Plan item kickoff

Extends [`/pull-request-kickoff`](../pull-request-kickoff/SKILL.md): follow it, doing what the sections below add at the steps they name.

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Plan-agnostic: never hardcode a plan id, item or branch. The brief is the item's record.

## At step 1: the item's plan

Follow [`plan-item-gathering.md`](../plan-item-kickoff/plan-item-gathering.md), with
this setup gate:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill plan-item-kickoff; echo "setup gate exit status: $?"
```

If the item's branch already exists, build on what is on it.

## At step 3: dependencies and structure

Also flag any dependency not ready. Read `plan-create/plan-schema.md` only when the plan
changes the plan's structure.

## At step 4: the item's record

The base follows dependency readiness. Once the pull request exists:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.item_bootstrap open --plan <plan-id> \
    --item <item-id> --branch <branch> --base <base-branch> \
    --session <this session's url> --pull-request-number <number>
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.item_bootstrap record --plan <plan-id> \
    --item <item-id> --status "in progress" [--roadmap-entry "<a new standing rule>"]
```

Both print a JSON report led by `status` and `exit_code`. `--roadmap-entry` takes only
a rule binding every later item, as one sentence. Then give the item's page on the plan
site, `plan_site_page_url <plan-id> <item-id>`, which the record's push rebuilds. Later
transitions follow [`manifest-staleness.md`](../plan-create/manifest-staleness.md).

## At step 5: the plan's tracking issue and the closing review

Work that needs more than this pull request goes to the plan's tracking issue and the
user. Once the work is pushed, at once run
`"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.kickoff_review` and run the code review
it prints; push its fixes before reporting.
