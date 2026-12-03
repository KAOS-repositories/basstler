---
name: pull-request-kickoff
description: Start new work from a description: gather its context, open its branch and draft PR, then plan or implement per the execution mode. Invoke as "/pull-request-kickoff {description}". Use when asked to start work no plan tracks.
allowed-tools: Bash, Read, Grep, Glob, Edit, Write, AskUserQuestion, Skill, EnterPlanMode, ExitPlanMode, mcp__github__list_pull_requests, mcp__github__pull_request_read, mcp__github__get_file_contents, mcp__github__update_pull_request, mcp__claude-code-remote__subscribe_pr_activity, mcp__github__create_pull_request
---

# Pull request kickoff

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Generic: never hardcode a branch or pull request. Starts new work on a branch and draft
pull request of its own; the brief is what the invocation describes. Step 1 creates
nothing.

## 1. Gather

Follow [`pull-request-gathering.md`](../pull-request-gathering.md), with this setup gate:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill pull-request-kickoff; echo "setup gate exit status: $?"
```

Then learn the pattern the work follows from what landed: for the files it will touch,
find the merged pull requests that last changed them (`git log <base> -- <paths>`) and
read their diffs and descriptions (`mcp__github__pull_request_read`), including
review-driven decisions.

## 2. Resolve the mode

Follow [`execution-modes.md`](../plan-item-mode/execution-modes.md) with
`--skill kickoff`, passing `--requested <mode>` only when the invocation named one.

## 3. Draft the plan

Check the unit of work with [`scope-decision.md`](../add-plan-item/scope-decision.md):
propose folding if nothing substantial remains once overlapping edits are removed;
otherwise name the overlapping files. Then plan what changes, in which files and order,
and how each part is verified (tests first). Cite each part's source (the brief, a
merged pull request, a standing rule) and flag any conflict between the brief and what
landed, and anything still open.

In `plan` mode present it with `ExitPlanMode` and stop. In `auto` mode it is settled;
the flags go into the pull request description. No git or code in this step.

## 4. Bootstrap, before the first edit

```bash
git checkout -b <branch> <base-branch>
git commit --allow-empty -m "Bootstrap <branch>"
git push -u origin <branch>
```

Then create the draft pull request yourself, so it is yours. The branch is the one this
session develops on.

Write the plan down:

- **The pull request description**: what was decided and why, with its assumptions.
- **The PR-progress note**: Plan, Done, Next as short lists, replaced rather than
  accumulated, saved with
  `"${CLAUDE_PLUGIN_ROOT}/hooks/save-pr-progress.sh" --branch <branch> --source <file>`
  as soon as the branch exists.

In `plan` mode the skill ends here.

## 5. Implement, in `auto` mode

Work the plan with tests first, committing in the user's own identity. Keep the pull
request a draft and its description and progress note true to the work; record
decisions as they are made, and stop to ask only past the bar in
[`execution-modes.md`](../plan-item-mode/execution-modes.md). Finish by pushing the
work, then report what was built and decided.
