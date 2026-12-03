---
name: issue-prompts
description: List an author's recent open issues and print one copyable /work-on prompt for each, judging whether it is a small fix (auto) or needs a plan first (plan); starts nothing. Invoke as "/issue-prompts [--author {login}] [--recent {n}]". Use when /work-on --issues routes to it.
allowed-tools: Bash, Read, mcp__github__issue_read
---

# Issue prompts

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

This skill starts nothing: it prints one prompt per issue for the user to run.

## 1. Check the setup

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill issue-prompts; echo "setup gate exit status: $?"
```

On any status but 0, follow
[`prerequisite-check.md`](../setup-personal-notes/prerequisite-check.md).

## 2. List the issues

Pass `--author` and `--recent` as the invocation gives them, `--recent 10` when it
names none:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.issue_work list [--author <login>] --recent <n>
```

It prints the newest open issues, pull requests left out.

## 3. Judge each issue

From its title and body alone:

- **`auto`**, a small fix: one clear change to a few files, with an obvious test and
  no design choice left open.
- **`plan`**, anything else: a design choice, several parts, or an unclear ask.

Also name the model it suits: `haiku` for a mechanical fix, `sonnet` for a contained
one, `opus` for design work. Skip an issue assigned to someone else, saying to whom,
and a plan's tracking issue, titled `[plan-tracking] <plan-id>`.

## 4. Print the prompts

For each issue, one line with its number, title, judgement and model, then its prompt
alone in a fenced block, with `--worktree` when the invocation has it:

```text
/work-on #<number> <auto|plan> [--worktree]
```

Run none of them.
