## Plan
- git_identity: ask GitHub for the login only when the notes repository is on GitHub
- Move GitHubPath out of github.repository_access (drops ~110 ms per git_identity call)
- package_modules(): parse a module's source only when asked about its main block
- Test bounding the Python start-ups of one session start
- Measure; then decide on one start-up for check-setup.sh's Python-backed rows

## Done
- Baseline: meta suite 7m38s on 4 cores; session start 23 Python start-ups (~7 s)
- Draft PR #404 opened, item recorded in progress

## Next
- Failing tests for git_identity's GitHub request and package_modules' lazy parse
