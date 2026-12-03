# Deciding how work gets done: auto mode, plan mode, or asking

Shared by the kickoff and resolve skills: hand the user a plan to approve, or go ahead
and do the work.

## The three modes

- **`plan`** — present the plan via `ExitPlanMode` and stop until the user approves it.
  Nothing is created before then.
- **`auto`** — draft the same plan, record it, and implement it without asking. The
  planning still happens and is written down; it just stops blocking. The user reviews
  the finished draft pull request. **The default.**
- **`ask`** — put the choice between the other two to the user.

## Resolving which one is in force

Run this after gathering the context, so that in `ask` mode the question comes with
something useful to say:

```bash
"${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" plan.item_mode resolve --skill <kickoff|resolve>
```

It prints one JSON object: `mode` (`ask` | `auto` | `plan`), `source`
(`invocation_argument` | `personal_setting` | `committed_default`), and the
`setting_key` and `personal_setting_path` behind it. An invocation argument beats a
personal setting, which beats the committed default, so pass `--requested <mode>` when
the invocation named one. Never infer the mode from anything else, such as how
well-specified the work looks or how the request was phrased.

To pin a mode, `/plan-item-mode <mode> [kickoff|resolve|both]`, or the script it calls:

```bash
"${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" plan.item_mode set --skill kickoff --skill resolve --mode <mode>
```

It writes the personal-notes branch: run it only when the user's answer carries a
standing preference ("always", "from now on", "stop asking me").

## When the mode is `ask`

Put it with `AskUserQuestion`, one question, two options in this order:

- **Implement now** — "I have what I need; go straight to the implementation and leave
  you a draft PR to review."
- **Plan first** — "Draft a plan and stop for your approval before touching anything."

Recommend one and say *why*, from what was gathered: whether the brief and the standing
rules settle the design calls, whether every dependency is ready, whether a merged pull
request set the pattern, whether anything is genuinely still open. What the gathered
material answers is not an open question, and not a reason to plan first.

## What `auto` mode still obliges

Autonomy is about not waiting for approval, not about skipping the record.

- **Write the plan down before implementing it**, in the PR-progress note and the pull
  request description, as an approved plan would have been.
- **Keep the pull request a draft**, its description matching what the work does.
- **Record decisions as you make them**, so the review reads the reasoning.
- **Judge the multi-PR scope anyway**: the rule that turns an approved plan into
  persistent plan items fires on plan-mode approval, which `auto` never reaches, so ask
  when the plan settles whether it spans more than one pull request or session.

## When `auto` mode still stops and asks

Stop and ask via `AskUserQuestion` when a decision changes the recorded scope or
contract (`plan.yaml`, `roadmap.md`, the brief), is not easily revertible, or departs
from the settled plan in a way a reviewer would not expect. Anything below that bar is
yours: decide it, record it, and carry on.
