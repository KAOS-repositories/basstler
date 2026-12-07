# Keeping a tracked plan item's record

The item's entry in `plan.yaml` and its page on the plan site, kept to what is true now.

## Planning

First record what you found, per [`manifest-staleness.md`](plan-create/manifest-staleness.md):
the real blocker in `blockers`, and `status` when it is wrong (`blocked`, `deferred`).
`notes` change only when what the item means changes. The record calls the item green,
approved or free of conflicts only on what this run read.

Also flag:

- Any dependency that regressed or still isn't safe to build on.
- Any conflict between what `blockers` or `notes` say and what the tracking issue says.

## Carrying it out

Rewrite the item's `blockers`, `notes` and `status` to say what is true now, replacing
a blocker whose recorded cause turned out to be wrong rather than adding to it; add a
roadmap entry only for a rule every later item must follow. The record's push rebuilds
the item's page on the plan site; link it with `plan_site_page_url <plan-id> <item-id>`.
