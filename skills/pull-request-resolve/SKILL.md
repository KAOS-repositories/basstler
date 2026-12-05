---
name: pull-request-resolve
description: Resolve what stalls a pull request - conflicts, CI, review threads, upstream reviews - on its existing branch, per the execution mode. Invoke as "/pull-request-resolve {pull-request-number}". Use when asked to resolve, unblock or resume a pull request no plan tracks.
allowed-tools: Bash, Read, Grep, Glob, Edit, Write, AskUserQuestion, Skill, EnterPlanMode, ExitPlanMode, mcp__github__list_pull_requests, mcp__github__pull_request_read, mcp__github__get_file_contents, mcp__github__update_pull_request, mcp__claude-code-remote__subscribe_pr_activity
---

# Pull request resolve

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Follow [`pull-request-rules.md`](../pull-request-rules.md) for every pull request it opens,
pushes to or answers reviews on.

Generic - nothing here may hardcode a specific pull request or branch. This skill is
for work that already has real state - a branch, a pull request, prior review - and
needs that state understood before deciding what to do next. It never creates a branch
or a pull request: work that has neither belongs to a kickoff skill. Every invocation
starts fresh in the current session; it does not try to detect or resume any other
session.

**Step 1 is research only - apart from the stack pass it starts with, it creates
nothing and writes no code.** Step 2 resolves the execution mode, and that mode
decides what happens next: `plan` presents the plan and stops until the user approves
it, `auto` carries it out on the existing branch without asking, and `ask` puts the
choice to the user. [`execution-modes.md`](../plan-item-mode/execution-modes.md) states
what each mode means and what it still obliges.

## 1. Gather the pull request's state

Follow [`pull-request-gathering.md`](../pull-request-gathering.md) for the pull
request's head branch, with this setup gate:

```bash
"${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill pull-request-resolve; echo "setup gate exit status: $?"
```

The branch's PR-progress note on the personal-notes branch, if it has one, is the
work's record. Then read **the live state of the work**, which is where the cause of a
stall almost always is:

- Fetch the pull request (`mcp__github__pull_request_read`, `method: "get"`) for its
  base and head branches and CI status (`method: "get_check_runs"`). Decide whether it
  conflicts with its base with git, never from GitHub's `mergeable_state`, which is
  computed lazily and reads `unknown` until it has been:

  ```bash
  "${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" stack merge-probe --remote <the remote of the pull request's repository> --base <base branch> --head <head branch>
  ```

  It fetches both branches - an upstream base from the upstream itself - and prints one
  JSON object: `verdict`, every `conflicting_paths` entry, the `base_location` it read
  and the `base_commit` and `head_commit` it merged. Exit 0 (`success`) is clean and 13
  (`merge-conflicts`) is conflicting; any other status means the conflict state is *not
  checked* - stderr says why - so say so, and never report the pull request as mergeable. Then read its review threads
  with

  ```bash
  "${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" review_comments save --pull-request <number>
  ```

  which saves them in the personal notes and prints them as JSON, each thread with
  its path, quoted code and comments. If it exits non-zero, relay its stderr, say the
  comments were not saved, and read the threads with `method: "get_review_comments"`
  instead; then its reviews (`method: "get_reviews"`) and
  plain comments (`method: "get_comments"`) — read every one, not just the most
  recent, since an older unresolved thread is exactly the kind of thing this
  skill exists to surface. A review submitted with a body and no inline
  comment appears only among the reviews: page through all of them and read
  every body, newest included, past the empty ones each inline reply files. A failing check or a requested-changes review is
  usually the actual blocker; state exactly which one and why, don't just
  say "CI is failing."
- Invoke `/upstream-reviews` for the branch and read every
  unresolved thread it reports — always, whatever state the fork PR is in. The
  branch may also have a pull request on the upstream, whose review threads
  none of the calls above can see, and a fork PR can look entirely clean while
  the work is in fact stalled on an upstream request for changes. Nothing this
  session can read tells it whether that upstream pull request exists — its
  GitHub scope is the fork alone, and the label recording the promotion can be
  missing while the upstream pull request exists, so its absence is no evidence.
  `/upstream-reviews`
  settles it where the read is permitted, and reports a branch with no upstream
  pull request as a clean answer, so a pre-check would buy nothing and skip the
  case this bullet exists to catch. If the dispatch or the run fails, don't let
  that fail the skill: mention it when drafting the plan (step 3) and
  continue — upstream state is valuable context, not a precondition.
- Read what's actually in the branch (`mcp__github__pull_request_read` for the
  diff/description, `mcp__github__get_file_contents` or a local `git fetch` +
  `git show` for the real file contents) before proposing anything — the plan must
  resolve the real, current state, not a guessed one. When the resolution involves
  matching an established pattern (e.g. a review comment asking this work to
  follow what a later pull request already settled on), read the merged pull
  requests that last changed the same files (`git log <base> -- <paths>`).

## 2. Resolve how the work gets resolved

Follow [`execution-modes.md`](../plan-item-mode/execution-modes.md): run its `resolve --skill resolve`
call, and if the answer is `ask`, put its question — with a recommendation
drawn from what step 1 just turned up, and the reasons behind it.

Do this only once step 1 is done. What decides the recommendation here
is whether the cause of the stall is actually identified: a named failing
check or review comment with an obvious fix argues for going ahead, and a
blocker whose real cause is still a guess argues for planning first.

Pass `--requested <mode>` when the user named a mode in the invocation
itself.

## 3. Draft the plan

A record - PR-progress note, pull request description, or any record an extending
skill keeps - calls the work green, approved or free of conflicts only when this run
read it so: the check runs, the reviews and the merge probe, naming the `head_commit`
they were read at. Whatever this run could not check is recorded as not checked,
never as fine.

Apply [`pull-request-gathering.md`](../pull-request-gathering.md)'s last section first:
anything you are about to raise as an open question is very often already answered by
the material step 1 gathered — here including the pull request's own review threads.

Also ask where the work belongs, by
[`scope-decision.md`](../add-plan-item/scope-decision.md). For a pull request no plan
tracks: whether a plan fits it - say which and why, and offer `/add-plan-item` rather
than adding it unasked. For a plan item: whether it should still exist separately -
folding it is often the resolution when nothing substantial remains once the
overlapping edits are removed, or when two items built the same thing.

Draft a concrete plan to resolve it: what's actually wrong (cite the specific failing
check, review comment, unresolved upstream review thread, or recorded blocker that's
the real cause — never a vague "something's blocking this"), what changes it requires,
in which files, in what order, and how each part will be verified. Cite where each
part of the plan came from so it can be sanity-checked against the source. Flag
explicitly, never silently paper over:

- Any conflict between what the record says and what the pull request's own review
  threads actually say.
- Any conflict between the fork PR's state and the upstream review: a fork
  PR that is green and out of draft while its upstream pull request has
  unresolved threads is exactly the stall this skill exists to surface.
- Whether upstream review state was read at all, when `/upstream-reviews` could not
  be run.
- Anything genuinely unresolved after the check above — say so rather
  than filling the gap with an assumption.

In `plan` mode, present it via `ExitPlanMode` and stop there — nothing below
happens until the user approves it, and whether to carry the approved plan
out in this session or a fresh one is their call. In `auto` mode, don't ask:
the plan is settled the moment it is drafted, and the flags above go into
the record described below instead of into a question.

Either way, write no code in this step — its only output is the plan itself.

## 4. Carry it out — `auto` mode only

Work the plan on the existing branch, honoring the standing conventions step 1
cross-checked: tests first per TDD, commits in the user's own git identity, no
assistant author or co-author trailer.

[`execution-modes.md`](../plan-item-mode/execution-modes.md) states what stays owed while doing it, and the
bar for stopping to ask anyway. Two things are this skill's own, because the
work is already underway rather than being started:

- **The record is an update, not a first draft.** Refresh the PR-progress note
  (`save-pr-progress.sh --branch <the branch> --source <file>`) and the pull request
  description to say what is true now, replacing what turned out to be wrong rather
  than adding to it. What the resolution was, and why, belongs in the pull request.
- **Whether the pull request goes back to draft after the push** depends on
  why it is out of draft, which its state tells apart:
  - **Promoted** — an upstream pull request opened from its branch is still
    open: the one `/upstream-reviews` reported in step 1, which a maintenance
    pass also links under `## Upstream pull request` in its description.
    Leave it ready: that review is still going, so the work is not finished,
    and this resolve's pushes reach it through the fork branch.
  - **Ready, and not promoted** — nothing recorded says who marked it ready.
    Leave it as it is and ask the user whether the work is finished before
    pushing anything; never flip it back on a guess.
  - **Draft** — keep it a draft.

Push the branch, from its checkout, only with
`"${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" maintenance push`: it checks the move
against a board it exports now and pushes only when that is clear. Any status
but 0 means nothing was pushed - never follow it with a `git push` of your own.

Finish by reporting what was wrong, what was changed, and what was decided —
in `auto` mode this report is the user's first look at the resolution.
