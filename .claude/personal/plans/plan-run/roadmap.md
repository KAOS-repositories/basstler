# /plan-run — standing rules

- Each plan item runs on its recommended model (the user, 2026-12-11); the judge runs on the
  model scale's top model.
- Three roles, three sessions, never the same one for one item: the orchestrator builds and
  judges nothing, the builder works the item, the judge reads the pull request and never the
  builder's transcript.
- The judge sorts open points by the reserved list, which is data, never by taste; merging a
  pull request and marking it ready stay the user's.
- The state is what is recorded (plan manifest, pull requests, posts); nothing lives only in
  the orchestrator's context, and a second run computes the same next step.
- The code uses basstler's own classes wherever one exists and follows AGENTS.md; every pull
  request: tests first with no live call, ruff check, basstler code-rules check, basstler
  skills build leaves no diff, label release:minor.
- Commits carry no assistant trailer, only a plain line "Made with AI assistance", and are
  signed off (git commit -s).
- Posts are GitHubPost classes sent as IssueComment, never through gh.
- Standing word the user gives once: child sessions may commit and push claude/* branches,
  open draft pull requests and be stacked on unmerged ones.
- It builds on plan agentic-loops and keeps its rules: settings are LoopSettings, step comments
  and guardrails are that plan's; nothing here builds a second one (the user, 2026-12-11).
- Items start now, from main, with no dependency on the per-item loop; the overlap with pull
  request 315 is reconciled when it lands (the user, 2026-12-11).
