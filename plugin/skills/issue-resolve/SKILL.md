---
name: issue-resolve
description: Resume work on a GitHub issue whose draft PR is open: read the issue's comments since the last session, then resolve its PR per the execution mode. Invoke as "/issue-resolve {#number|number|url}". Use when /work-on routes to it.
allowed-tools: Bash, Read, Grep, Glob, Edit, Write, AskUserQuestion, Skill, EnterPlanMode, ExitPlanMode, mcp__github__list_pull_requests, mcp__github__pull_request_read, mcp__github__get_file_contents, mcp__github__update_pull_request, mcp__claude-code-remote__subscribe_pr_activity, mcp__github__issue_read
---

# Issue resolve

Extends [`/pull-request-resolve`](../pull-request-resolve/SKILL.md): follow it, doing what the sections below add at the steps they name.

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Generic: never hardcode an issue, branch or pull request. The brief is the issue itself,
read live, and what was said on it since the last session is what this run answers.

## At step 1: the issue and its pull request

Use this setup gate instead of the base's:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill issue-resolve; echo "setup gate exit status: $?"
```

Then read the issue:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.issue_work brief <issue> [--branch <branch>]
```

The pull request to resolve is the one of its `mentioning_pull_requests` whose
description closes the issue; if none or several do, ask which. Run the brief again
with `--branch` set to that pull request's head branch: its `comments` are then those
posted since that branch's progress note was last saved (`comments_since`), every one
when it never was. Gather the pull request as the base does.

## At step 3: answer the discussion

Each comment since the last session is answered by the plan or flagged as still open.

## At step 4: keep it closing the issue

The pull request description keeps closing the issue.
