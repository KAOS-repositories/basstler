# Stewardship of basstler

basstler is open source and stays open source. BasstlerHub is a separate, paid, hosted
service built on basstler, the way GitHub is built on git. This page says where the line
between the two runs, and what we promise about it.

## Where the line runs

**basstler holds everything that works out an answer for one developer**, on their own
computer or in their own repository's workflows:

- Review triage's engine: every proof that a change is mechanical, the reason a file
  still needs review, the `review-triage` commands and the workflow a repository installs
  itself.
- The code rules, their checkers and their fixes, `code-rules fix` included.
- Stacked pull request maintenance, upstream reviews, plans, personal notes and the skills.
- The plan site published to GitHub Pages, and the team plan store.

**BasstlerHub holds what needs a server, stored state or a team**: a GitHub App that runs
basstler on every push, a review interface built on triage's verdicts, viewed state and
policies shared by a team's reviewers, editing plans from the page, sign-in, and
team dashboards.

A rule of thumb for a new feature: if it *decides* what a change or a plan's state is, it
belongs in basstler. If it *presents* that decision, *runs* it for people, or *remembers*
state for a team, it may belong in BasstlerHub.

## What we promise

- **No feature leaves basstler for BasstlerHub.** Once a feature is in basstler, it stays
  in basstler.
- **The engine is never split.** No proof, rule or analysis is kept back for
  BasstlerHub. What BasstlerHub shows a reviewer, anyone can reproduce with basstler and
  check.
- **basstler stays under the [Apache License 2.0](LICENSE).** Contributions are licensed
  under it with no contributor licence agreement, so no single party could relicense
  them later.
- **BasstlerHub builds on basstler's releases.** A change BasstlerHub needs in basstler
  is made here first, as a public pull request, for everyone.
