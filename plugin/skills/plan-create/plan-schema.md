# `plan.yaml` schema reference

The full field-by-field reference for a plan manifest: a generalized
replacement for one-off master-roadmap docs when tracking a
multi-PR/multi-session initiative. A structured `plan.yaml` drives
generation; a sibling `roadmap.md` carries the plan's standing rules. Both
hold only what a future session needs to act - see "Size limits" below.

This document lives on `main`, alongside the tooling that reads it — it is
generic, plan-agnostic reference material, so every clone has it with no
setup. The **plan data it describes** is the opposite: it is never merged
into `main`, living only on the personal-notes branch (`${NOTES_BRANCH}`, `claude/personal-notes`
by default — see [`resolve-personal-notes-config.sh`](../../hooks/resolve-personal-notes-config.sh)
for how that's resolved), exactly like the personal notes and `pr-progress/*.md`.

New to the system and want to see it end to end before reading the schema?
Start with [`example-walkthrough.md`](./example-walkthrough.md), a short
worked example from a plan-mode idea to its page on the plan site. A complete,
schema-conformant manifest you can read alongside this reference is
committed at [`example/plan.yaml`](./example/plan.yaml), with its standing
rules at [`example/roadmap.md`](./example/roadmap.md).

## Layout

```
.claude/personal/plans/
  _generated/
    branch-index.tsv          (generated - do not hand-edit, see below)
  _hub.yaml                   (the plan site's hub file - see basstler.plan_site.hub)
  <plan-id>/
    plan.yaml
    roadmap.md
```

`<plan-id>` is a short kebab-case slug — it's the directory name, the `id`
field inside `plan.yaml`, and the key the generated reverse index uses.
Entries that are not plans start with `_`, which a kebab-case slug never does, so they
can never collide with a plan's directory.

## `plan.yaml` schema (schema_version: 1)

```yaml
schema_version: 1
id: <plan-id>                  # matches the directory name
title: "Human-readable title"
description: >
  One short paragraph.
default_repository: <owner>/<repo>   # used by every item unless it sets its own `repository`
                                     # and the repository whose checkout saves the plan
                                       # (roadmap.md is a fixed sibling filename, not configurable)
tracking_issue: <int, optional> # see "Proposing structural changes" below
landed_item_count: <int, optional> # written by the save: items that landed and were dropped
focus: [<area>, ...]  # optional: the areas of work the plan serves, which its items inherit
                      # (see "Kind and focus")

waves:                         # ordered phases, purely organizational
  - id: <wave-id>
    name: "Human-readable name"
    description: "optional"

tracks:                        # a parallel line of work within a wave
  - id: <track-id>
    name: "Human-readable name"
    wave: <wave-id>
    description: "optional"

items:                         # the actual trackable units of work - flat,
                                # not nested under wave/track, so any item can
                                # depend_on any other regardless of nesting
  - id: <item-id>               # defaults to `branch` if omitted; must be
                                 # unique. Prefer the real branch name unless
                                 # it's an auto-generated session slug, in
                                 # which case a readable id is worth the
                                 # divergence.
    title: "What this item does"
    branch: <branch-name>       # the actual git branch, once one exists; no other
                                 # item, in this plan or another, names it
    repository: null            # optional, overrides default_repository
    pull_request_number: <int or null>  # the real GitHub PR number, once one exists
    track: <track-id>
    depends_on: [<item-id>, ...]  # structural/stacking dependency - a bare id for
                                   # an item of this plan, <plan-id>/<item-id> for
                                   # one in another plan (see below)
    depends_on_merged: [<entry>, ...]  # optional: the depends_on entries that must be merged,
                                   # not only out of draft, before this item starts
    depends_on_pushes_done: [<entry>, ...]  # optional: the depends_on entries whose pushes must be
                                   # done, though still drafts; never also under depends_on_merged
    pushes_done_at: <commit>       # optional: the full commit id this item's pull request takes
                                   # no more pushes after; see "Needing a dependency's pushes done"
    external_dependencies:       # optional, written by `plan-handover --without-dependencies`:
      - reference: <plan-id>/<item-id>   # one record per item of a plan not kept alongside
        title: ...                       # this one that the item stacked on, as it stood
        status: ...                      # when handed over; never resolved. Also: plan_description,
                                         # branch, pull_request_url, notes
    status: not started | in progress | blocked | deferred | done  # underscores (not_started) still read
    recommended_model: opus | sonnet | haiku  # required: the Claude Code alias suited to the item's
                                               # difficulty; see "Choosing the recommended model"
    kind: bug | maintenance | feature  # required on new items by default: what the item does to the code
    focus: <area>  # optional: the one area the item serves, replacing the plan's focus
    session: <url or omitted>
    notes: "short, freeform"
    blockers: ["freeform reasons", ...]   # optional, defaults to []
    performed_by: session | owner  # optional, defaults to session; see "Steps the owner performs"
    commands: ["<command>", ...]   # optional: what the owner runs for an owner's step, in order
    decision: experiment-verdict   # optional: what an owner's step asks its owner to decide; see "Decisions the owner makes"
    done_when: ["<argument>", ...] # optional: the arguments of the basstler command whose
                                   # success proves the item done; see "Done checks"
```

Validation is not documentation-only: `plan/validation.py` enforces this
schema on every plan site build and every `save-plan.sh`, and `/plan-create` drafts against the
same checks. If this document and that module ever disagree, the module is
the authority.

### Choosing the recommended model

The skill that creates an item sets its `recommended_model` from how hard the task is,
and the plan site preselects it on the item's action buttons. The values are the Claude
Code aliases, which always resolve to the newest model of the family:

- `haiku` - mechanical, well-specified edits that follow a pattern already in the code.
- `sonnet` - ordinary implementation: a feature or fix whose design the item's `notes`
  already settle.
- `opus` - design-heavy, cross-cutting or ambiguous work, where the item must decide how
  something should be built.

Every new item carries one: `save-plan.sh` refuses an item the saved plan does not hold yet
unless it has a `recommended_model`, `item_bootstrap record` refuses a new item without
`--recommended-model`, and `/plan-create` and `/add-plan-item` set it from the task's
difficulty. An item saved before the field existed may keep none, and nothing fills in a
default for it. Session start names the branch's plan's items that have none (the
`recommended models` line): judge each by difficulty and set it with `item_bootstrap update
--recommended-model`.

### Kind and focus

`kind` says what an item does to the code: `bug` fixes wrong behaviour, `maintenance` improves
the code or removes duplication without changing behaviour, `feature` adds a capability.

`focus` says which areas of work a plan serves, as a list, since one body of work can serve
several. An item may name one area of its own, which replaces its plan's. An item that serves
several areas is split into one item per area; never drop areas until one is left, which hides
work the item still does. The areas are subclasses of `FocusArea` that a playbook declares, each
named after its class without `Area` (`ToolingArea` is `tooling`). basstler declares none, and
`focus` must name an area the project's playbook declares, so leave it out until there is one.

Every value is validated on save. A save refuses a new item without a `kind` while the
playbook holds a `NewItemRequirement` for it, which the default playbook does; a project
that leaves the component out of its own playbook makes `kind` optional. Items saved
before the requirement may keep none.

### Why `status` is deliberately thin

`status` is only ever the session's own manual planning assessment. It
never encodes draft/ready-for-review/merged/closed/CI-green/mergeable —
those are fetched live from GitHub every time the plan site is built, so
they can never go stale in the manifest. The plan's page shows both side by
side and flags any item where the two disagree (e.g. `status: done` on a PR
that's still open) — this is the actual mechanism that replaces
"a session has to notice a note is stale by accident."

**One exception, shown without a flag.** Most drift needs a person to interpret
it, but "GitHub confirms this PR is merged" has exactly one correct state: `done`.
The page shows a merged item as `done` whatever its `status` says; the manifest
follows at the next session start, which records every plan's merged items done
and drops them.

### Needing a dependency merged

A `depends_on` entry is satisfied once its item is done, merged, or has a pull request out of
draft: enough to stack a branch on. Where the item must not start before the dependency has
*merged* - it reads what the merge publishes, or runs on the default branch - list that entry
under `depends_on_merged` too, spelled as in `depends_on`.

### Needing a dependency's pushes done

Some steps act on a dependency's pull request while it is still a draft and are undone by
its next push: marking its files viewed, for one. List that entry under
`depends_on_pushes_done`. The dependency releases it once its session, after its last push,
records `basstler goal pushes-done <plan-id>/<item-id> "$(git rev-parse HEAD)"`, and only
while the pull request's head is still that commit: a later push makes the dependent wait
again until a new last push is recorded.

### Steps the owner performs

Some steps no session's credential can take: storing a secret, running a command on the
owner's own computer. Such a step is an item with `performed_by: owner`. It has no branch,
pull request or `recommended_model`, and its `commands` list what the owner runs, in order.
No "Start now" is offered for it: the plan page and a goal's path show it as the owner's,
with its commands. Items that depend on it wait until its `status` is `done`.

### Decisions the owner makes

An owner's step may carry `decision: experiment-verdict`: it asks its owner how an
experiment ends. The plan and goal pages then show a button per answer - *Accept & split*,
*Keep iterating*, *Drop* - each copying `/plan-experiment-verdict <plan-id>/<item-id>
<verdict>` for a session. A text box above the buttons holds the owner's request, which
follows the command; *Keep iterating* will not copy without one. The step's `notes` say what
each verdict involves for that experiment.

### Done checks

An item whose completion a command can prove carries that command's arguments as `done_when`:
what follows `basstler` on the command line, one list entry per argument. `basstler goal check
<goal-id>` runs the check of every step of the goal's path that has one and waits for nothing,
and sets each step whose check exits 0 to `done`. Only basstler's own commands run, never a
shell line, and the plan site's build never runs one. An owner's step without a check is
recorded with `basstler goal mark-done <plan-id>/<item-id>`.

### Depending on an item in another plan

A `depends_on` entry is a bare `<item-id>` when it names an item of the same
plan, and `<plan-id>/<item-id>` when it names one in another plan. Neither
kebab-case id can contain a `/`, so the two forms never collide, and a plan
that depends on nothing outside itself never has to know the form exists.

A precondition in another plan is such a reference, never a `blockers` sentence:
it is checked like any dependency, shown as a chip opening that item's card, and
its live pull request state is read from its own plan's `default_repository`.

Four rules, each rejected outright rather than passed over:

- The plan must be in the plans directory, and the item must be in that plan.
  An unknown plan or item is refused with the same shape of error an unknown
  same-plan id already gets.
- A reference must not name **this** plan's own id — the bare id already names
  that item, and one edge should not have two spellings.
- A reference has exactly two halves. A third segment would have to mean a
  plan inside a plan, which means nothing.
- A cross-plan reference needs the plans directory to resolve against, so a
  manifest carrying one is refused when the tooling was given no directory
  (`--plans-dir`, see [`SKILL.md`](./SKILL.md)). Accepting it unchecked is how
  an unresolvable dependency used to count as *ready*.

A save refuses removing an item another plan or a goal still names: to move
items, save them in their new plan, then everything naming them, then the plan
they leave. A finished item is marked done, not removed.

The cycle check runs over the resulting union graph, so a loop that closes
through another plan is caught even though neither manifest can see it alone.
Indentation is unaffected: an item's indent level is its depth in the
**same-plan** dependency chain, since an item in another plan has no card on
this page to indent under.

Only the plans some entry actually names are read, and only their manifests —
never their roadmaps, and never a plan nothing here depends on. What reaches
the page from a foreign plan is one chip per reference: the reference text, the
foreign item's title, its plan's title, and its live state. Keeping one plan's
page from carrying another plan's contents is the whole point of a
per-plan size budget.

### Why items are flat, not nested under wave/track

A track can span or reprioritize across waves, and `depends_on` needs to
reference any other item directly by id. Nesting would either duplicate
items across waves or force awkward cross-links. Tag each item with the
`track` it belongs to instead; look up that track's `wave` for grouping on
the plan's page.

## The generated reverse index

`.claude/personal/plans/_generated/branch-index.tsv` maps every item's
`branch` (across every plan) to that plan's `id`. A branch carries exactly one
item: a save refuses a branch another item already names, so an item folded into
another leaves its `branch` off and says in its `notes` where it lands. It is regenerated by
[`save-plan.sh`](../../hooks/save-plan.sh) in the same commit as any
`plan.yaml`/`roadmap.md` push, by scanning every `plans/*/plan.yaml` — never
hand-maintained, so it cannot drift out of sync with the manifests it's
derived from.

`session-start.sh` reads it to auto-load the parent plan's `plan.yaml` +
`roadmap.md` into `CLAUDE.local.md` whenever the checked-out branch appears
in some plan's `items[]`, exactly like the existing per-branch PR-progress
lookup already does for `pr-progress/<branch>.md`.

## Creating a new plan

[`plan-create/SKILL.md`](../plan-create/SKILL.md) (`/plan-create <plan-id>`)
automates this: it gathers the plan's scope (an existing freeform roadmap doc
to migrate, named branches/PRs to cross-check live, or plain conversation),
drafts a schema-conformant `plan.yaml`/`roadmap.md`, validates it against the
same checks the plan site's build runs, asks before assuming anything that's a
real structural judgment call, then runs `save-plan.sh` itself, whose push
builds the plan's page.

## Size limits

Every session that loads a plan pays for every line of it, so the plan holds
only what a future session needs to act. `save-plan.sh` enforces this with
the limits `packages/plan/src/basstler/plan/size_limits.py` names (`Measure`):

- **Landed items are dropped on save**, with every dependency entry and goal
  target naming them. A plan left with no items is removed, as is a goal left
  with no targets.
- **Fields are bounded**: items per plan, characters of the description,
  characters of each item's `notes`, blockers per item and characters of each.
  `notes` hold the item's scope and the decisions that bind it, not a log of
  sessions; a blocker names what is awaited and from whom, in a sentence.
- **`roadmap.md` is a list of standing rules**: a `# ` title, then `- `
  entries (continuation lines indented two spaces), bounded in count and
  length. Any other line - a dated section, a paragraph, a heading - is
  refused.
- **PR progress notes** are bounded too, enforced by `save-pr-progress.sh`:
  the plan, what is done, and what is next.

A save over a limit is refused with every violation named. Read one item
rather than the manifest with
`"${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" plan.manifest_tools item <file> --id <item-id>`.

## Editing an existing plan

Fetch the personal-notes branch, note the commit you read
(`git rev-parse "${PERSONAL_NOTES_REFERENCE}"`), copy `plans/<plan-id>/plan.yaml` and
`roadmap.md` to scratch files, edit them, then run

```bash
"${BASSTLER_PLUGIN_ROOT}/hooks/save-plan.sh" <plan-id> --manifest <file> --roadmap <file> \
  --read-at <commit>
```

to push both files and regenerate the reverse index in one commit. The save
applies each top-level field, item and roadmap you changed since `<commit>`
onto the branch as it is now, so another session's edit to a different item
survives; it refuses (exit 3) when someone else changed the same part, and
retries a push the branch rejected. A retry only re-merges edits to *different*
parts; when the refusal names a part, read the branch's current value and redo that edit
against it, then save again. Without `--read-at`, your files overwrite
whatever changed before the save first fetches. The push
rebuilds the plan's page on the plan site, and `save-plan.sh` prints its address.

## Proposing structural changes (broadcast via a tracking issue)

Editing `status`, `notes`, or `blockers` on an item you're actively working is
a normal edit — do it directly, as above. **Structural** changes (adding a
wave, deferring a track, splitting an item, reprioritizing) are different:
they're judgment calls about the whole plan, not just the one item a session
happens to be sitting on — but there is no designated steward gatekeeping
them. Any session can make one directly, but only after asking the user in the
session itself (e.g. via `AskUserQuestion`) — a structural change is the
user's call, not something to infer and apply unilaterally just because
editing the manifest directly is technically allowed.

Once confirmed, if a plan has a `tracking_issue` (its number, in the
repository named by `default_repository`), the session **also comments on that
issue describing the change**, in addition to editing `plan.yaml` directly —
it's a coordination mailbox, not a work item, and is subscribable exactly like
a PR (GitHub issue-comment subscription works identically whether the number
is an issue or a PR). This is not a proposal awaiting approval from a
gatekeeping session: the user reviews structural changes there themselves, and
the comment is the shared record every other session working the plan can
check. `/plan-create` creates the tracking issue (titled
`[plan-tracking] <plan-id>`) when bootstrapping a new plan and records its
number as `tracking_issue` in `plan.yaml`.

**Staying aware while working an item.** A session working an item in a plan
that has a `tracking_issue` reads that issue's comments when it starts and
again before each push - not just the session making a structural change -
since every structural change is posted there. No tool delivers an issue's
comments as they arrive: the pull-request activity subscription refuses an
issue. Only a tracking pull request (the fallback below) can be subscribed to.
`session-start.sh`'s written header reminds a session of this when it
auto-discovers the plan.

**Fallback when a repo has Issues disabled**: some repos disable Issues
entirely — GitHub returns a `410` on creation attempts. When that happens,
`/plan-create` falls back to an empty-commit, permanently-draft **tracking
PR** instead (same subscribable-mailbox mechanism, just a PR instead of an
issue) and still records its number under the same `tracking_issue` field —
the field name describes the *role* (a tracking mailbox), not literally "must
be a GitHub Issue object." Whoever reads it should check which kind it
actually is (an issue-vs-PR read call distinguishes them) before building a
link, rather than assuming.

If a plan has no `tracking_issue` set, there's no mailbox yet — structural
edits go straight to `plan.yaml` as before (single-session plans, or ones
predating this convention, don't need one).

## Checking a plan

Every plan's page is on the plan site, rebuilt on every push to the notes branch;
`plan_site_page_url <plan-id>` prints its address.

Between builds, a plan's page asks GitHub's REST API whether each draft pull
request blocking a dependency is now ready for review or merged; when no draft
holds a not-started item back any longer, its chip clears and its "Start now"
button appears. The question is unauthenticated, so it answers only for
public repositories, within GitHub's per-address rate limit; otherwise the page
stays as built.
