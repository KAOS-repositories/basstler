### Plan
- `basstler.github.post`: PostSection, GitHubPost (marker + sections, render and parse back), PostMarkdown wire form
- NewIssue/IssueComment bodies typed GitHubPost; add_comment takes a post
- Post classes for main-tests runs, maintenance hand-back and landed comments, handover closing and taken-over comments
- Checker refusing `gh issue/pr comment|create|review` command lines in Python

### Done
- All of the plan implemented; post, main-failure, stack, plan and checker tests green locally
- Pre-commit hooks pass (format, code rules, AGENTS.md, skills build, ruff)

### Next
- Full suite run, commit, push; mark #343 ready for review once CI is green
