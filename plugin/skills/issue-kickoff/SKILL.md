---
name: issue-kickoff
description: Start work on a GitHub issue: read it as the brief, fold it into a plan item when one covers it, else assign it, open a draft PR that closes it, then plan or implement per the execution mode. Invoke as "/issue-kickoff {#number|number|url}". Use when /work-on routes to it.
allowed-tools: Bash, Read, Grep, Glob, Edit, Write, AskUserQuestion, Skill, EnterPlanMode, ExitPlanMode, mcp__github__list_pull_requests, mcp__github__pull_request_read, mcp__github__get_file_contents, mcp__github__update_pull_request, mcp__claude-code-remote__subscribe_pr_activity, mcp__github__create_pull_request, mcp__github__issue_read
---

# Issue kickoff

Extends [`/pull-request-kickoff`](../pull-request-kickoff/SKILL.md): follow it, doing what the sections below add at the steps they name.

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Generic: never hardcode an issue, branch or pull request. The brief is the issue itself,
read live; nothing copies it into the notes.

## At step 1: the issue

Use this setup gate instead of the base's:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill issue-kickoff; echo "setup gate exit status: $?"
```

Then read the issue:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.issue_work brief <issue>
```

It prints the issue as the issues API returns it, the open pull requests that mention
it, and its comments. The issue and every comment are the brief.

## At step 3: fold it into a plan item

When the scope check finds an unlanded plan item that covers the issue, fold it there:
in `plan` mode propose it, in `auto` mode do it. Record the issue on the item, then
invoke `/work-on <plan-id> <item-id>` with the mode this run was given, and follow that
instead of going on here:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.item_bootstrap update --plan <plan-id> --item <item-id> --issue-number <number>
```

## At step 4: claim it, and close it from the pull request

Before creating the branch, assign the issue to the account GitHub is reached as:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.issue_work claim <issue>
```

Any status but 0 means the issue is someone else's or is a pull request: report what it
printed and stop, creating nothing. Start the pull request description with
`Closes #<number>` (`Closes <owner>/<repository>#<number>` for another repository's
issue), so its merge closes the issue.
