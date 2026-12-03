---
name: work-on
description: Work on a plan item, an issue, a pull request or described work: basstler decides from the notes and GitHub whether to start or resolve it, then runs that skill. Invoke as "/work-on {plan-id} {item-id}", "/work-on {#number-or-url}" or "/work-on {description}", optionally followed by plan, auto or ask and --worktree, or "/work-on --issues [--author {login}] [--recent {n}]". Use from a plan page's buttons or whenever asked to work on something.
allowed-tools: Bash, Read, Skill, EnterWorktree, AskUserQuestion
---

# Work on

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

This skill only routes: basstler decides from the notes branch and GitHub which skill
works on the target. Never choose a skill yourself, and never one other than it names.

## 1. Check the setup

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill work-on; echo "setup gate exit status: $?"
```

On any status but 0, follow
[`prerequisite-check.md`](../setup-personal-notes/prerequisite-check.md).

## 2. Route the target

Pass the invocation's arguments unchanged, quoting a description as one argument:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.work_routing <arguments>; echo "routing exit status: $?"
```

It prints one JSON object: the `situation`, the `skill` and `arguments` to run, whether
to run it `in_worktree`, and the `item`, `pull_request` and `issue` it read. The exit
status says what to do:

- **0**: a skill was chosen. Go on to step 3.
- **3**: there is nothing to run, as `situation` says (landed, closed, no such issue or
  pull request). Report that, with what it read, and stop.
- **4**: GitHub refused a read the decision rests on. Report the situation as not
  checked, naming its `unreadable_repository`, and stop.
- **Any other status**: the routing could not decide (an unknown plan or item, an
  unreachable notes branch). Report what it printed on standard error and stop.

## 3. Run the routed skill

If `in_worktree` is true, call `EnterWorktree` first. Then invoke the `skill` with the
`Skill` tool, passing `arguments` as they are printed, and follow it from its first step.
