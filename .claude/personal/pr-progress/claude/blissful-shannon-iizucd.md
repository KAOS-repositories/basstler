## Plan
- Kickoff code review, then push its fixes
## Done
- docs group (6 tools, owner-approved), uv.lock; docs/conf.py, docs/index.md over every existing page
- SETUP.md's two out-of-tree links to GitHub (owner's choice); DOCUMENTATION(_BUILD) in basstler.locations
- CI `docs` job: sphinx-build -W; local -W build, ruff, code-rules check, core + review-triage tests pass
## Next
- Review findings; mark ready once CI is green
