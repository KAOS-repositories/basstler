---
name: plan-recommend-models
description: Judge and set the difficulty of plan items, which decides the model and effort each is recommended on. Invoke as "/plan-recommend-models {plan-id} [{item-id}...]". Use when session start lists items without a recommended model, and from plan-create and add-plan-item when they add items.
allowed-tools: Bash, Read
---

# Plan recommend models

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Gives plan items the `difficulty` the task calls for. A model scale turns it into the model
and effort the plan site shows on the item's action buttons. Nothing is set without a
judgement of the item.

## 1. Pick the items

- Named items: those the caller passed.
- Otherwise: the plan's items without a difficulty.

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.manifest_tools unmodelled-items <plan.yaml>
```

prints their ids comma-separated; empty output means there is nothing to do.

When the user asks to judge a plan again, the items are every item that is not `done`,
whatever they hold: a `recommended_model` written before items had a difficulty only says
which of three models was picked, not which of the five levels the item is.

## 2. Judge each item

Read the item's `title`, `notes` and roadmap section, then choose by
[`plan-schema.md`](../plan-create/plan-schema.md)'s "Choosing the difficulty". Judge the task,
never the model you would like to run it on: the scale picks the model. Never apply one
difficulty to every item, and never pick a default for the ones you could not judge: read
more of the item, or ask the user with `AskUserQuestion`.

## 3. Set it

- **An item the saved plan holds:**

  ```bash
  "${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" plan.item_bootstrap update \
      --plan <plan-id> --item <item-id> --difficulty <difficulty>
  ```

- **An item not saved yet:** write `difficulty: <difficulty>` into its `plan.yaml` entry
  and leave the save to the caller.
- **An item not drafted yet** (`/add-plan-item`): report the difficulty; the caller passes
  it as `--difficulty` to `record`.

Report each item with its difficulty, the one-line reason, and the model and effort the
user's scale chooses for it, which `basstler model-scale show` prints.
