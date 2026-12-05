# Choosing an item's difficulty

The skill that creates an item sets its `difficulty` from how hard the task is:

- `mechanical` - well-specified edits that follow a pattern already in the code.
- `routine` - an ordinary feature or fix whose design the item's `notes` already settle.
- `intricate` - a settled design that is hard to carry out: it spans several modules, or
  many cases that interact.
- `design` - the item must decide how something is built.
- `open-ended` - the item must first find out what to build.

A *model scale* turns the difficulty into the model and effort to work the item with, and
the plan site shows it on the item's action buttons:

| difficulty | `standard` | `max` |
| --- | --- | --- |
| `mechanical` | Haiku, medium effort | Opus, medium effort |
| `routine` | Sonnet, medium effort | Opus, high effort |
| `intricate` | Sonnet, high effort | Opus, xhigh effort |
| `design` | Opus, medium effort | Fable, medium effort |
| `open-ended` | Opus, high effort | Fable, high effort |

The scale is each person's own, and `standard` is in force until they pick another:
`basstler model-scale show` prints yours with what it chooses, and `basstler model-scale set
max` picks the scale meant for a Claude Max subscription. The setting is `_model-scale.yaml`
beside the plans on your notes branch. A plan page preselects the choice of its owner's
scale and lists every other scale's, so a reader on another subscription picks theirs.

Every new item carries a difficulty: `save-plan.sh` refuses an item the saved plan does not
hold yet unless it has one, `item_bootstrap record` refuses a new item without
`--difficulty`, and `/plan-create` and `/add-plan-item` set it from the task. Nothing fills
in a default for an item that has none. Session start names the branch's plan's items that
have none (the `recommended models` line): judge each and set it with `item_bootstrap update
--difficulty`.

An item saved before items had a difficulty holds a `recommended_model` instead, which
still reads as the difficulty that model stood for: `haiku` as `mechanical`, `sonnet` as
`routine`, `opus` as `design`. Judging it again on the five levels and setting its
`difficulty` replaces that reading.
