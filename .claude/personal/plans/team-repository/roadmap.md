# team-repository — standing rules

- Plans stay in plan.yaml. Once basstler-v3 (#99) lands, build every item here on v3, not v2: code runs through the basstler CLI (not bash hooks or python -m modules), and v3's roadmap rules apply.
- Every piece of team state lives in the team repository: shared plans on its default branch, each member's notes on their own notes/<login> branch, so no two people write one branch.
- One source per fact: plan.yaml owns structure, status and notes; GitHub owns pull request, CI and review state. Nothing copies one into another.
- A solo setup keeps working unchanged: every team setting defaults to the personal notes.
- The store works without BasstlerHub; BasstlerHub's teams build on it and never need a second store.
