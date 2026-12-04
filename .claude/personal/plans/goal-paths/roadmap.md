# goal-paths - standing rules

- A step's order and state are computed from the plans and live pull request state, never stored a second time.
- No command taken from the notes branch runs anywhere but `basstler plan check`, and never in the site build.
- Every part ships tests against a fixture copy of the #220 runbook's plans.
- While the experiment runs, each commit belongs to one future item, so the split moves commits and never untangles them.
- A goal file lists milestones, each a title and the items it bundles; the path shows one step per milestone, done when all its items are, and folds a plan's chain of items into the milestone that needs it, so a goal across many plans stays readable.
- Beside the plans' depends_on, a goal may say one step waits for another for the goal's sake only, such as every engine item waiting for the review loop. The path layers by both, and marks which waits are the goal's and which the plans'.
- A goal names lanes - lines of work several people carry side by side - and puts each milestone in one, with the person who owns the lane. The path reports each lane's progress and what is ready in it, so a team splits one goal by lane.
- A goal file holds a description, links to the research behind it, and a short note on each milestone and lane; goal path and the goal page show them beside the steps.
- Goals get pages of their own under the hub, listed beside the repositories and filtered by the repositories their items live in.
