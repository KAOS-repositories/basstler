### Plan
- Board (PlanBoardPost, BoardCard, PlanBoard), in-place comment (TrackingIssueBoard, IssueCommentEdit), command and workflows: one PR
- Setup offer split to private-plans-board-setup (owner confirmed; #134 comment posted)

### Done
- e5bc4253: board rendering and in-place comment; fa7782b4: command, reusable plan-board-update.yml, BoardWorkflow caller
- hub, github, core, plan, rules, basstler suites green locally at fa7782b4; pre-commit (ruff, code-rules) passes
- Board checked against GitHub's Markdown API: commands render as <pre lang="text">

### Next
- /code-review high --fix 349, push its fixes
- CI on fa7782b4 not read yet
