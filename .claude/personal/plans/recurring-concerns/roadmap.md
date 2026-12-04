# Recurring concerns - standing rules

- A comment is saved in the notes of the repository it was written in; nothing from a private repository reaches a public notes branch.
- Every comment keeps its author: the user's concerns and other reviewers' concerns are counted apart.
- A concern label a model proposes is an opinion until the user confirms it; counts use confirmed labels only.
- The agent proposes and the user decides: nothing in a bundle is applied until the user accepts it.
- The user sets the threshold; its default comes from recurrence-experiment, never from a guess.
- Test first: every item starts with a failing pytest test, on recorded thread pages and mocked GitHub, never live.
- Related work: Getafix (Bader et al., 2019) and Refazer (Rolim et al., 2017) learn fixes from examples of human fixes; Tricorder (Sadowski et al., 2015) keeps an analysis only while developers find it useful.
- The loop and criteria research behind this plan: https://claude.ai/artifact/RAaDwupvLXBY4A4fn7kqcd (summary and recommendations) and https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/agent-loops (a copy with its sources, and which item each source supports).
