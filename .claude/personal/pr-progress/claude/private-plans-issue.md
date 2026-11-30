### Plan
- Repository.issue_comment_path, IssueCommentEdit (PATCH), PostedIssueComment carries its id
- WaveSection.every_wave_of(plan), shared by PlanPage and the board
- PlanBoardPost + plan_board.md template rendering each wave as a table of item cards (ItemClassifier, ItemAction.command)
- PlanBoardComment: edit the tracking issue's comment for the plan in place, post one if none
- python -m basstler.plan_site.plan_board over a repository's notes branch
- Reusable .github/workflows/plan-board.yml and a caller template for private repositories; setup offers it

### Done
- Bootstrapped: branch claude/private-plans-issue, draft PR #349, item recorded in progress

### Next
- Tests first for the comment edit and the board rendering
