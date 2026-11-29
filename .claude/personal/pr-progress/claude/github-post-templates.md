### Plan
- `basstler.github.post`: PostSection, GitHubPost (marker + sections, render and parse back), PostBody wire form
- NewIssue/IssueComment bodies typed GitHubPost; add_comment takes a post
- Post classes for main-tests runs, maintenance hand-back and landed comments, handover closing and taken-over comments
- Checker refusing `gh issue/pr comment|create` command lines in Python

### Done
- Draft PR #343, plan item recorded in progress

### Next
- Tests first for GitHubPost round trip, then the conversions
