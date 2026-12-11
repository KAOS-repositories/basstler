---
name: upstream-reviews
description: Report a fork branch's upstream pull request - its CI checks, what each failed check left behind and its unresolved review threads - from the comment the fork's Action mirrors onto the fork pull request. Invoke as "/upstream-reviews [{fork-pull-request-number}|{branch}]". Use when asked what upstream reviewers or CI said about a contributed branch.
allowed-tools: Bash, Read, Skill
---

# Upstream reviews

Run commands as [`running-commands.md`](../running-commands.md) says, with
`${CLAUDE_PLUGIN_ROOT}` as the `${BASSTLER_PLUGIN_ROOT}` it and every linked document name.

Reports the checks and review state of a fork branch's pull request on the
upstream repository. Generic and fork-agnostic: nothing here may hardcode a
repository, owner, or branch name.

**This skill only reads the upstream.** It never comments on, reviews, resolves,
or otherwise modifies anything there: the upstream belongs to its reviewers.

## How the review reaches the session

The fork's own Action reads the upstream and keeps what it read in **one comment
on the fork pull request**. The session reads only that comment, on the fork, so
nothing here ever reaches the upstream or waits for a run.

- The Action lives on the fork's `basstler/upstream-reviews` branch, which shares
  no history with the project and never touches the fork's default branch. Setup
  installs it and session start keeps it at the session's basstler release.
- A refresh pushes a commit to `basstler/upstream-reviews-refresh/<fork pull
  request>`. That starts the run, which edits the comment, then deletes the branch.
  Maintenance asks for one whenever it pushes or contributes a branch.
- For each failed check, the comment quotes the job's log where the run may read it,
  else the lines the check run flagged. The fork's own token cannot read another
  repository's job logs. Storing a token of yours as the fork's Actions secret
  `BASSTLER_UPSTREAM_READ_TOKEN` lets the run quote the logs too. A classic token
  with no scopes, or a fine-grained one with public read-only access, is enough
  for a public upstream.

## 0. One-time prerequisites

Follow [`prerequisite-check.md`](../setup-personal-notes/prerequisite-check.md)
with this skill's gate. Its checks include the upstream and the fork's Action, so
a missing one runs the setup instead of failing later:

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" setup.gate --skill upstream-reviews; echo "setup gate exit status: $?"
```

## 1. Resolve the target, the fork and the upstream

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" stack configuration
```

Read `fork_repository`, `fork_remote` and `upstream_repository` from its output.
Take the target from the skill's argument: a bare number is a *fork* pull request
number, anything else is a branch name. With no argument, use the current branch
(`git rev-parse --abbrev-ref HEAD`).

## 2. Read the mirrored review

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" upstream_reviews.mirror read \
  --fork <fork owner/name> (--pull-request <number> | --branch <branch>)
```

It prints when the review was mirrored, at which commit of the branch, and the
report. If that commit is not the branch's head, or the user asks for the latest
state, or nothing is mirrored yet, ask for a refresh (step 3) and present what is
there now.

## 3. Ask for a refresh

```bash
"${CLAUDE_PLUGIN_ROOT}/hooks/basstler.sh" upstream_reviews.mirror refresh \
  --fork <fork owner/name> --upstream <upstream owner/name> --remote <fork_remote> \
  (--pull-request <number> | --branch <branch>)
```

It returns within about 20 seconds, once the run has started, and prints the run's
link. Never wait for the run: say the refreshed review is read on the next call
(step 2), with that link. By exit status:

- **0**: the run started.
- **3**: the Action could not be asked. Its message says why: the branch is not
  installed or predates the mirror (run the install command it names, then step 3
  once more), or no run started (Actions are off on the fork; give the user the
  link it names, since enabling Actions there once is all it takes).

## 4. Present it

Reproduce the report's substance in the session: the checks verdict with every
check that did not pass, what each failed check left behind, and every unresolved
thread with its author, `file:line`, and comment text. Do not summarize away the
comment bodies: the point of the skill is that the reviewer's actual words reach
the session without the user retyping them.

A check still running reads as `pending`, which is not the same as passing. A
failed check whose excerpt was read from its annotations says so; mention once
that the optional `BASSTLER_UPSTREAM_READ_TOKEN` secret would quote its log.

If a command exits non-zero, report its error rather than an empty result. A
branch never contributed upstream has nothing mirrored: relay that as a clean
answer, not an error.
