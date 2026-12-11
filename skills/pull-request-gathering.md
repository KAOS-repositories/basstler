# Gathering the context of work on a pull request

## Setup

Run [`prerequisite-check.md`](setup-personal-notes/prerequisite-check.md)'s check
first, with the setup gate the running skill's `SKILL.md` gives.

## The stack

Run `/stacked-pr-maintenance stacked-on=<branch>` before reading anything else,
naming the work's branch, or for work not started yet the branch it will be cut
from. Then fix any conflict on that branch or one it is stacked on (on that branch's
own pull request) and run the pass again. A project that names no upstream
is caught up with its own remote, and nothing is promoted. When that branch is the
base itself, there is no stack to pass over: run only
`"${BASSTLER_PLUGIN_ROOT}/hooks/basstler.sh" maintenance fast-forward`. If the pass
stops, say so, with what it printed, wherever you report on the stack or the work's
conflicts, and never call the stack checked.

## The project's rules

Read `AGENTS.md` (else `CLAUDE.md`) and `CLAUDE.local.md`, if present; what you
propose honors them.

## Before raising an open question

Re-read the rules, the work's record and any pull request or thread it cites: most
questions are answered there. Ask only what is still open, and say what
you checked.
